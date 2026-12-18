"""Producto 5 · Implantación de Odoo para GenteFit (DevsHub, UOC FP.452).

Lleva a Odoo 18 la infraestructura de GenteFit por XML-RPC, con la misma conexión que el Producto 4
(odoo/conexion_odoo.py y el fichero odoo/.env que deja el instalador).

Cada paso busca antes de crear, así que se puede volver a ejecutar sin duplicar nada.

Uso (desde la carpeta odoo/):
    python p5/carga_p5.py todo        módulos + bloque 1 + bloque 3 + bloque 2 (sin los cierres finales)
    python p5/carga_p5.py modulos     instala las apps y los módulos OCA (año fiscal, cierre, libro mayor, AEAT)
    python p5/carga_p5.py config      bloque 1: plan contable, empresa, usuarios y roles, contactos, productos, horario
    python p5/carga_p5.py pedido      bloque 3: tramitación de pedidos (4 escenarios logísticos)
    python p5/carga_p5.py fiscal      bloque 2: años y periodos, cuentas, asientos, facturas, pago conjunto,
                                      AEAT, cierre de 2025 con apertura de 2026 y reapertura de 2025
    python p5/carga_p5.py cierres     bloque 2 (final): cierre manual de periodos y nuevo cierre de 2025
                                      SIN apertura. Ejecutadlo al final, después de las capturas.
    python p5/carga_p5.py resumen     qué hay cargado (útil para el informe)

Contraseña de los usuarios de ejemplo: se pide al ejecutar `config` (o variable GENTEFIT_DEMO_PASSWORD).
Si se deja vacía, los usuarios se crean sin contraseña (no pueden entrar hasta que el admin les ponga una).
"""
import getpass
import os
import sys
import xmlrpc.client
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # odoo/ -> conexion_odoo
sys.path.insert(0, str(Path(__file__).resolve().parent))         # odoo/p5 -> datos_p5

from conexion_odoo import conectar_o_salir  # noqa: E402
import datos_p5 as D  # noqa: E402

# Apps estándar + módulo propio + módulos OCA. El orden no importa: Odoo resuelve las dependencias.
MODULOS = [
    "l10n_es", "contacts", "sale_management", "purchase", "stock", "hr",
    "gentefit_erp",                                    # tablas, formularios y roles de GenteFit
    "date_range", "account_fiscal_year", "account_fiscal_month",   # años fiscales y periodos mensuales
    "account_fiscal_year_closing", "account_lock_date_update",     # cierre/apertura y bloqueo de periodos
    "account_financial_report",                        # libro mayor, sumas y saldos, antigüedad...
    "l10n_es_aeat_mod303", "l10n_es_aeat_mod347", "l10n_es_vat_book",  # informes para la AEAT
]

ZONA = ZoneInfo("Europe/Madrid")
CTX = {"lang": "es_ES", "tz": "Europe/Madrid"}
HOY = date.today()


def titulo(texto):
    print(f"\n=== {texto} ===")


def ok(texto):
    print(f"  [OK] {texto}")


def aviso(texto):
    print(f"  [!]  {texto}")


class Carga:
    def __init__(self, odoo):
        self.o = odoo
        self._refs = {}

    # ------------------------------------------------------------ utilidades sobre execute_kw
    def x(self, modelo, metodo, *args, contexto=None, **kw):
        kw["context"] = {**CTX, **(contexto or {})}
        return self.o.ejecutar(modelo, metodo, *args, **kw)

    def accion(self, modelo, metodo, ids, contexto=None, **kw):
        """Llama a un botón. Algunos devuelven None, que XML-RPC no sabe enviar: no es un error."""
        try:
            return self.x(modelo, metodo, ids, contexto=contexto, **kw)
        except xmlrpc.client.Fault as ex:
            if "cannot marshal None" in ex.faultString:
                return None
            raise

    def buscar(self, modelo, dominio, limite=None, **kw):
        if limite:
            kw["limit"] = limite
        return self.x(modelo, "search", dominio, **kw)

    def uno(self, modelo, dominio):
        ids = self.buscar(modelo, dominio, limite=1)
        return ids[0] if ids else False

    def leer(self, modelo, ids, campos):
        return self.x(modelo, "read", ids, campos)

    def asegurar(self, modelo, dominio, valores, actualizar=True):
        """Busca por `dominio`; si existe lo actualiza (opcional) y si no, lo crea. Devuelve el id."""
        rid = self.uno(modelo, dominio)
        if rid:
            if actualizar and valores:
                self.x(modelo, "write", [rid], valores)
            return rid
        return self.x(modelo, "create", valores)

    def ref(self, xmlid):
        """Id de un registro por su identificador externo (módulo.nombre)."""
        if xmlid not in self._refs:
            modulo, nombre = xmlid.split(".", 1)
            datos = self.x("ir.model.data", "search_read", [("module", "=", modulo), ("name", "=", nombre)],
                           ["res_id"], limit=1)
            if not datos:
                raise RuntimeError(f"No existe {xmlid}. ¿Está instalado el módulo {modulo}?")
            self._refs[xmlid] = datos[0]["res_id"]
        return self._refs[xmlid]

    def cuenta(self, codigo):
        rid = self.uno("account.account", [("code", "=", codigo)])
        if not rid:
            raise RuntimeError(f"No existe la cuenta {codigo} en el plan contable.")
        return rid

    def impuesto(self, nombre):
        """Impuestos del PGC español: s_iva21b (venta bienes 21 %), p_iva10_bc (compra bienes 10 %)..."""
        return self.ref(f"account.{self.empresa}_account_tax_template_{nombre}")

    def diario(self, tipo, codigo=None):
        dominio = [("type", "=", tipo)] + ([("code", "=", codigo)] if codigo else [])
        return self.uno("account.journal", dominio)

    @property
    def empresa(self):
        if "_empresa" not in self.__dict__:
            self._empresa = self.x("res.users", "read", [self.o.uid], ["company_id"])[0]["company_id"][0]
        return self._empresa

    @staticmethod
    def utc(dia, hora):
        """Fecha y hora local de Barcelona -> texto UTC, que es como Odoo guarda los Datetime."""
        h, m = map(int, hora.split(":"))
        local = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=ZONA)
        return local.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%d %H:%M:%S")

    # ================================================================== MÓDULOS
    def modulos(self):
        titulo("Módulos")
        self.x("ir.module.module", "update_list")
        encontrados = self.x("ir.module.module", "search_read", [("name", "in", MODULOS)], ["name", "state"])
        faltan = sorted(set(MODULOS) - {m["name"] for m in encontrados})
        if faltan:
            raise RuntimeError(f"Odoo no encuentra {', '.join(faltan)}. ¿Habéis ejecutado preparar_p5.py "
                               "y reiniciado Odoo (docker compose up -d --build)?")
        pendientes = [m["id"] for m in encontrados if m["state"] != "installed"]
        if pendientes:
            print(f"  Instalando {len(pendientes)} módulos (puede tardar 1-3 minutos)...")
            self.accion("ir.module.module", "button_immediate_install", pendientes)
        # quien ejecuta la carga necesita el rol más alto de GenteFit para crear salas, sesiones...
        self.x("res.users", "write", [self.o.uid], {"groups_id": [(4, self.ref("gentefit_erp.group_direccion")),
                                                            (4, self.ref("account.group_account_user"))]})
        ok(f"{len(MODULOS)} módulos instalados: {', '.join(MODULOS)}")

    # ================================================================== BLOQUE 1 · CONFIGURACIÓN
    def config(self):
        self.plan_contable()
        self.datos_empresa()
        self.usuarios_y_roles()
        self.categorias_contactos()
        self.contactos()
        self.categorias_productos()
        self.productos()
        self.horario_y_reservas()

    def plan_contable(self):
        titulo("Bloque 1 · Plan contable español (PGC pymes) y euro")
        emp = self.leer("res.company", [self.empresa], ["chart_template", "currency_id"])[0]
        if emp["chart_template"] == "es_pymes":
            ok("La empresa ya usa el PGC de pymes 2008")
            return
        # La BD del P4 se creó antes de fijar España, así que tiene el plan genérico en dólares.
        if self.x("account.move", "search_count", [("state", "=", "posted")]):
            raise RuntimeError("Hay asientos contabilizados con el plan genérico: Odoo no deja cambiar de plan. "
                               "Cread una base de datos nueva con el instalador del P4.")
        eur = self.buscar("res.currency", [("name", "=", "EUR"), ("active", "in", [True, False])])
        self.x("res.currency", "write", eur, {"active": True})
        ajustes = self.x("res.config.settings", "create", {"chart_template": "es_pymes"})
        self.accion("res.config.settings", "execute", [ajustes])
        ok(f"Plan contable cambiado de {emp['chart_template']} a es_pymes · moneda EUR")

    def datos_empresa(self):
        titulo("Bloque 1 · Datos de la empresa")
        valores = dict(D.EMPRESA, country_id=self.ref("base.es"))
        provincia = self.uno("res.country.state", [("country_id", "=", valores["country_id"]), ("code", "=", "B")])
        if provincia:
            valores["state_id"] = provincia
        self.x("res.company", "write", [self.empresa], valores)
        self.x("res.company", "write", [self.empresa], {"fiscalyear_last_day": 31, "fiscalyear_last_month": "12"})
        ok(f"{D.EMPRESA['name']} · NIF {D.EMPRESA['vat']} · {D.EMPRESA['city']}")

    def usuarios_y_roles(self):
        titulo("Bloque 1 · Departamentos, usuarios, roles y empleados")
        clave = os.environ.get("GENTEFIT_DEMO_PASSWORD")
        if clave is None and sys.stdin.isatty():
            clave = getpass.getpass("  Contraseña para los usuarios de ejemplo (Intro = sin contraseña): ")
        departamentos = {n: self.asegurar("hr.department", [("name", "=", n)], {"name": n}) for n in D.DEPARTAMENTOS}
        usuario_base = self.ref("base.group_user")
        empleados = {}
        for login, nombre, rol, puesto, dpto, jefe, actividades in D.PERSONAL:
            grupos = [usuario_base] + [self.ref(g) for g in D.ROLES[rol]]
            valores = {"name": nombre, "login": login, "email": f"{login}@gentefit.test",
                       "groups_id": [(6, 0, grupos)], "lang": "es_ES", "tz": "Europe/Madrid"}
            if clave:
                valores["password"] = clave
            uid = self.asegurar("res.users", [("login", "=", login), ("active", "in", [True, False])], valores)
            emp_vals = {"name": nombre, "user_id": uid, "job_title": puesto, "department_id": departamentos[dpto],
                        "work_email": f"{login}@gentefit.test", "es_monitor": bool(actividades)}
            if jefe:
                emp_vals["parent_id"] = empleados[jefe]
            empleados[login] = self.asegurar("hr.employee", [("user_id", "=", uid)], emp_vals)
            if actividades:
                acts = self.buscar("gentefit.actividad", [("codigo", "in", actividades)])
                self.x("hr.employee", "write", [empleados[login]], {"actividad_ids": [(6, 0, acts)]})
                for a in acts:
                    self.x("gentefit.actividad", "write", [a], {"monitor_ids": [(4, empleados[login])]})
            ok(f"{nombre:<24} {login:<14} rol {rol}")
        # responsables de departamento
        for dpto, login in [("Dirección", "laura.martin"), ("Recepción", "jordi.puig"),
                            ("Actividades dirigidas", "jordi.puig"), ("Administración", "elena.ruiz"),
                            ("Almacén", "pau.ferrer")]:
            self.x("hr.department", "write", [departamentos[dpto]], {"manager_id": empleados[login]})
        self.empleados = empleados
        if not clave:
            aviso("Usuarios sin contraseña: ponedles una desde Ajustes > Usuarios para entrar con ellos.")

    def categorias_contactos(self):
        titulo("Bloque 1 · Categorías de clientes y proveedores")
        self.cat_contacto = {}
        for padre, hijas in D.CATEGORIAS_CONTACTO.items():
            pid = self.asegurar("res.partner.category", [("name", "=", padre), ("parent_id", "=", False)], {"name": padre})
            self.cat_contacto[padre] = pid
            for h in hijas:
                self.cat_contacto[h] = self.asegurar("res.partner.category", [("name", "=", h), ("parent_id", "=", pid)],
                                                     {"name": h, "parent_id": pid})
            ok(f"{padre}: {', '.join(hijas)}")

    def contactos(self):
        titulo("Bloque 1 · Proveedores y clientes")
        es = self.ref("base.es")
        for nombre, nif, cat, ciudad, email in D.PROVEEDORES:
            self.asegurar("res.partner", [("vat", "=", nif)], {
                "name": nombre, "is_company": True, "vat": nif, "city": ciudad, "country_id": es, "email": email,
                "supplier_rank": 1, "category_id": [(6, 0, [self.cat_contacto["Proveedores"], self.cat_contacto[cat]])]})
        ok(f"{len(D.PROVEEDORES)} proveedores")
        for nombre, nif, cat, ciudad, email in D.EMPRESAS_CLIENTE:
            self.asegurar("res.partner", [("vat", "=", nif)], {
                "name": nombre, "is_company": True, "vat": nif, "city": ciudad, "country_id": es, "email": email,
                "customer_rank": 1, "category_id": [(6, 0, [self.cat_contacto["Clientes"], self.cat_contacto[cat]])]})
        alta = date(2026, 1, 15)
        for i, (nombre, cat) in enumerate(D.SOCIOS):
            usuario = nombre.split()[0].lower().translate(str.maketrans("áéíóúàèòïüç", "aeiouaeoiuc"))
            self.asegurar("res.partner", [("name", "=", nombre)], {
                "name": nombre, "email": f"{usuario}.{i + 1}@correo.test", "city": "Barcelona", "country_id": es,
                "customer_rank": 1, "gentefit_socio": cat.startswith("Socio"),
                "gentefit_alta": (alta + timedelta(days=17 * i)).isoformat(),
                "category_id": [(6, 0, [self.cat_contacto["Clientes"], self.cat_contacto[cat]])]})
        ok(f"{len(D.EMPRESAS_CLIENTE)} empresas con convenio y {len(D.SOCIOS)} clientes particulares")

    def categorias_productos(self):
        titulo("Bloque 1 · Categorías de productos")
        todas = self.ref("product.product_category_all")
        raiz = self.asegurar("product.category", [("name", "=", "GenteFit"), ("parent_id", "=", todas)],
                             {"name": "GenteFit", "parent_id": todas})
        self.cat_producto = {}
        for padre, hijas in D.CATEGORIAS_PRODUCTO.items():
            pid = self.asegurar("product.category", [("name", "=", padre), ("parent_id", "=", raiz)],
                                {"name": padre, "parent_id": raiz})
            for h in hijas:
                self.cat_producto[h] = self.asegurar("product.category", [("name", "=", h), ("parent_id", "=", pid)],
                                                     {"name": h, "parent_id": pid})
            ok(f"GenteFit / {padre}: {', '.join(hijas)}")

    def productos(self):
        titulo("Bloque 1 · Productos, existencias y reglas de reposición")
        if not getattr(self, "cat_producto", None):
            self.categorias_productos()
        compra = self.ref("purchase_stock.route_warehouse0_buy")
        stock = self.x("stock.warehouse", "search_read", [], ["lot_stock_id"], limit=1)[0]["lot_stock_id"][0]
        iva_venta = {21: self.impuesto("s_iva21b"), 10: self.impuesto("s_iva10b")}
        iva_compra = {21: self.impuesto("p_iva21_bc"), 10: self.impuesto("p_iva10_bc")}
        for codigo, nombre, cat, pvp, coste, iva, existencias, proveedor, repos in D.PRODUCTOS:
            prov = self.uno("res.partner", [("name", "=", proveedor)])
            tmpl = self.asegurar("product.template", [("default_code", "=", codigo)], {
                "name": nombre, "default_code": codigo, "categ_id": self.cat_producto[cat],
                "type": "consu", "is_storable": True, "sale_ok": True, "purchase_ok": True,
                "list_price": pvp, "standard_price": coste, "invoice_policy": "delivery",
                "taxes_id": [(6, 0, [iva_venta[iva]])], "supplier_taxes_id": [(6, 0, [iva_compra[iva]])],
                "route_ids": [(6, 0, [compra])]})
            self.asegurar("product.supplierinfo", [("product_tmpl_id", "=", tmpl), ("partner_id", "=", prov)],
                          {"product_tmpl_id": tmpl, "partner_id": prov, "price": coste, "delay": 3, "min_qty": 1})
            prod = self.buscar("product.product", [("product_tmpl_id", "=", tmpl)])[0]
            # existencias iniciales: solo la primera vez (si el producto aún no tiene movimientos)
            if existencias and not self.buscar("stock.quant", [("product_id", "=", prod), ("location_id", "=", stock)]):
                q = self.x("stock.quant", "create", {"product_id": prod, "location_id": stock,
                                                    "inventory_quantity": existencias},
                           contexto={"inventory_mode": True})
                self.accion("stock.quant", "action_apply_inventory", [q])
            if repos:
                self.asegurar("stock.warehouse.orderpoint", [("product_id", "=", prod)], {
                    "product_id": prod, "location_id": stock, "product_min_qty": repos[0],
                    "product_max_qty": repos[1], "trigger": "manual"})
        ok(f"{len(D.PRODUCTOS)} productos almacenables (Kettlebell 12 kg y Rueda abdominal sin existencias)")

        ingreso = self.uno("account.account", [("code", "=", "705001")]) or self.cuenta("705000")
        for codigo, nombre, cat, precio in D.SERVICIOS:
            self.asegurar("product.template", [("default_code", "=", codigo)], {
                "name": nombre, "default_code": codigo, "categ_id": self.cat_producto[cat], "type": "service",
                "sale_ok": True, "purchase_ok": False, "list_price": precio, "invoice_policy": "order",
                "taxes_id": [(6, 0, [self.impuesto("s_iva21s")])], "property_account_income_id": ingreso})
        clase = self.buscar("product.product", [("default_code", "=", "SRV-CLASE")])[0]
        self.x("gentefit.actividad", "write", self.buscar("gentefit.actividad", []), {"product_id": clase})
        ok(f"{len(D.SERVICIOS)} servicios (cuotas, bonos y entrenamiento personal)")

    def horario_y_reservas(self):
        titulo("Bloque 1 · Horario de dos semanas y reservas (lista de espera)")
        empleados = getattr(self, "empleados", None) or {
            login: self.uno("hr.employee", [("user_id.login", "=", login)]) for login, *_ in D.PERSONAL}
        lunes = HOY - timedelta(days=HOY.weekday()) + timedelta(days=7)  # la semana que viene
        sesiones = {}
        for semana in (0, 1):
            for dia, hora, act, sala, monitor in D.HORARIO:
                fecha = lunes + timedelta(days=7 * semana + dia)
                inicio = self.utc(fecha, hora)
                act_id = self.uno("gentefit.actividad", [("codigo", "=", act)])
                sid = self.asegurar("gentefit.sesion", [("actividad_id", "=", act_id), ("fecha_inicio", "=", inicio)], {
                    "actividad_id": act_id, "sala_id": self.uno("gentefit.sala", [("name", "=", sala)]),
                    "monitor_id": empleados[monitor], "fecha_inicio": inicio, "plazas": 16}, actualizar=False)
                sesiones[(semana, dia, act)] = sid
        ok(f"{len(sesiones)} sesiones programadas desde el {lunes:%d/%m/%Y}")

        socios = self.buscar("res.partner", [("gentefit_socio", "=", True)], order="id")
        maria = self.uno("res.partner", [("name", "=", "María García López")])
        sara = self.uno("res.partner", [("name", "=", "Sara Romero Gil")])
        otros = [s for s in socios if s not in (maria, sara)]

        def reservar(sesion, clientes):
            for c in clientes:
                if not self.buscar("gentefit.reserva", [("sesion_id", "=", sesion), ("partner_id", "=", c),
                                                        ("state", "!=", "cancelada")]):
                    self.x("gentefit.reserva", "create", {"sesion_id": sesion, "partner_id": c})

        # Ejemplo del enunciado del P1: zumba del lunes a las 19:00 llena; María y Sara a la lista de espera
        zumba = sesiones[(0, 0, "ZUMBA")]
        reservar(zumba, otros[:16] + [maria, sara])
        z = self.leer("gentefit.sesion", [zumba], ["name", "plazas_ocupadas", "en_espera"])[0]
        ok(f"{z['name']}: {z['plazas_ocupadas']}/16 plazas y {z['en_espera']} en espera (María 1.ª, Sara 2.ª)")
        reservar(sesiones[(0, 1, "SPIN")], otros[:10])
        reservar(sesiones[(0, 0, "YOGA")], otros[4:12])
        reservar(sesiones[(0, 1, "BPUMP")], otros[2:16])
        reservar(sesiones[(1, 0, "ZUMBA")], otros[:6] + [maria])
        ok("Reservas de ejemplo en spinning, yoga, body pump y la zumba de la semana siguiente")

    # ================================================================== BLOQUE 3 · PEDIDOS Y LOGÍSTICA
    def producto(self, codigo):
        return self.buscar("product.product", [("default_code", "=", codigo)])[0]

    def pedido_venta(self, ref, cliente, lineas):
        """Crea (o recupera) un pedido de venta identificado por su referencia de cliente."""
        so = self.uno("sale.order", [("client_order_ref", "=", ref)])
        if not so:
            so = self.x("sale.order", "create", {
                "partner_id": self.uno("res.partner", [("name", "=", cliente)]), "client_order_ref": ref,
                "order_line": [(0, 0, {"product_id": self.producto(c), "product_uom_qty": q}) for c, q in lineas]})
        if self.leer("sale.order", [so], ["state"])[0]["state"] in ("draft", "sent"):
            self.accion("sale.order", "action_confirm", [so])
        return so

    def validar_albaran(self, picking, backorder=True):
        """Entrega o recibe lo que haya disponible. Si falta algo, deja un albarán pendiente (backorder)."""
        info = self.leer("stock.picking", [picking], ["state", "name"])[0]
        if info["state"] in ("done", "cancel"):
            return info["name"]
        self.accion("stock.picking", "action_assign", [picking])
        movs = self.x("stock.move", "search_read", [("picking_id", "=", picking)],
                      ["product_uom_qty", "quantity", "picking_code"])
        for m in movs:
            cantidad = m["product_uom_qty"] if m["picking_code"] == "incoming" else m["quantity"]
            self.x("stock.move", "write", [m["id"]], {"quantity": cantidad, "picked": True})
        res = self.accion("stock.picking", "button_validate", [picking])
        if isinstance(res, dict) and res.get("res_model") == "stock.backorder.confirmation":
            ctx = res.get("context", {})
            wiz = self.x("stock.backorder.confirmation", "create", {
                "pick_ids": [(6, 0, [picking])],
                "backorder_confirmation_line_ids": [(0, 0, {"picking_id": picking, "to_backorder": backorder})]},
                contexto=ctx)
            self.accion("stock.backorder.confirmation", "process" if backorder else "process_cancel_backorder",
                        [wiz], contexto=ctx)
        return info["name"]

    def facturar_pedido(self, so):
        """Factura lo entregado (o lo pedido, en servicios) con el asistente estándar y la contabiliza."""
        antes = set(self.leer("sale.order", [so], ["invoice_ids"])[0]["invoice_ids"])
        estado = self.leer("sale.order", [so], ["invoice_status"])[0]["invoice_status"]
        if estado != "to invoice":
            return []
        ctx = {"active_model": "sale.order", "active_ids": [so], "active_id": so}
        wiz = self.x("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered"}, contexto=ctx)
        self.accion("sale.advance.payment.inv", "create_invoices", [wiz], contexto=ctx)
        nuevas = sorted(set(self.leer("sale.order", [so], ["invoice_ids"])[0]["invoice_ids"]) - antes)
        self.accion("account.move", "action_post", nuevas)
        return nuevas

    def cobrar(self, facturas, fecha=None, diario=None):
        """Registra un único pago para todas las facturas (si alguna queda pendiente)."""
        facturas = [f["id"] for f in self.leer("account.move", facturas, ["payment_state"])
                    if f["payment_state"] in ("not_paid", "partial")]
        if not facturas:
            return
        ctx = {"active_model": "account.move", "active_ids": facturas}
        vals = {"group_payment": True, "journal_id": diario or self.diario("bank")}
        if fecha:
            vals["payment_date"] = fecha
        wiz = self.x("account.payment.register", "create", vals, contexto=ctx)
        self.accion("account.payment.register", "action_create_payments", [wiz], contexto=ctx)

    def albaranes(self, origen, tipo="outgoing", estados=None):
        dominio = [("origin", "=", origen), ("picking_type_code", "=", tipo)]
        if estados:
            dominio.append(("state", "in", estados))
        return self.buscar("stock.picking", dominio, order="id")

    def pedido(self):
        titulo("Bloque 3 · Escenario A: pedido de empresa con existencias (venta → entrega → factura → cobro)")
        so = self.pedido_venta("CONV-TD-2026-12", "Tecnologías Diagonal S.L.",
                               [("SUP-BAR-CHO", 24), ("SUP-ISO-LIM", 24), ("ACC-SHK-700", 10)])
        nombre = self.leer("sale.order", [so], ["name"])[0]["name"]
        for p in self.albaranes(nombre):
            ok(f"Albarán {self.validar_albaran(p)} entregado")
        fac = self.facturar_pedido(so)
        if fac:
            self.cobrar(fac)
        ok(f"{nombre}: entregado, facturado y cobrado")

        titulo("Bloque 3 · Escenario B: producto sin existencias (entrega parcial → reposición → compra → resto)")
        so = self.pedido_venta("CLUB-APN-001", "Club Atletisme Poblenou", [("MAT-EST-6", 6), ("MAT-KET-12", 4)])
        nombre = self.leer("sale.order", [so], ["name"])[0]["name"]
        primero = self.albaranes(nombre)[0]
        ok(f"Albarán {self.validar_albaran(primero)}: se entregan las esterillas; las kettlebells quedan pendientes")
        # reposición: la regla de la kettlebell (mín. 2, máx. 6) propone la compra al proveedor
        kett = self.producto("MAT-KET-12")
        regla = self.uno("stock.warehouse.orderpoint", [("product_id", "=", kett)])
        po = self.uno("purchase.order.line", [("product_id", "=", kett), ("order_id.state", "!=", "cancel")])
        if not po:
            self.accion("stock.warehouse.orderpoint", "action_replenish", [regla])
            po = self.uno("purchase.order.line", [("product_id", "=", kett)])
        po = self.leer("purchase.order.line", [po], ["order_id"])[0]["order_id"][0]
        info = self.leer("purchase.order", [po], ["name", "state", "order_line", "amount_total"])[0]
        if info["state"] in ("draft", "sent"):
            # la regla pide hasta el máximo (6) + lo que falta del pedido
            self.accion("purchase.order", "button_confirm", [po])
        for r in self.albaranes(info["name"], "incoming"):
            ok(f"Recepción {self.validar_albaran(r)} de {info['name']} (FitEquip Iberia)")
        if not self.leer("purchase.order", [po], ["invoice_ids"])[0]["invoice_ids"]:
            self.accion("purchase.order", "action_create_invoice", [po])
            facturas = self.leer("purchase.order", [po], ["invoice_ids"])[0]["invoice_ids"]
            self.x("account.move", "write", facturas, {"invoice_date": HOY.isoformat(), "ref": "FE-2026-0412"})
            self.accion("account.move", "action_post", facturas)
        ok(f"Compra {info['name']} confirmada, recibida y con su factura de proveedor")
        for p in self.albaranes(nombre, estados=["confirmed", "assigned", "waiting"]):
            ok(f"Albarán pendiente {self.validar_albaran(p)} entregado al recibir la mercancía")
        fac = self.facturar_pedido(so)
        if fac:
            self.cobrar(fac)
        ok(f"{nombre}: completo, facturado y cobrado")

        titulo("Bloque 3 · Escenario C: devolución de un shaker defectuoso (devolución → abono)")
        so_a = self.uno("sale.order", [("client_order_ref", "=", "CONV-TD-2026-12")])
        nombre_a = self.leer("sale.order", [so_a], ["name"])[0]["name"]
        entrega = self.albaranes(nombre_a, estados=["done"])[0]
        if not self.buscar("stock.picking", [("return_id", "=", entrega)]):
            ctx = {"active_id": entrega, "active_ids": [entrega], "active_model": "stock.picking"}
            wiz = self.x("stock.return.picking", "create", {"picking_id": entrega}, contexto=ctx)
            shaker = self.producto("ACC-SHK-700")
            lineas = self.x("stock.return.picking.line", "search_read", [("wizard_id", "=", wiz)], ["product_id"])
            for l in lineas:
                self.x("stock.return.picking.line", "write", [l["id"]],
                       {"quantity": 1 if l["product_id"][0] == shaker else 0})
            res = self.accion("stock.return.picking", "action_create_returns", [wiz], contexto=ctx)
            devolucion = res["res_id"]
            ok(f"Devolución {self.validar_albaran(devolucion)} recibida en almacén")
        abono = self.facturar_pedido(so_a)
        if abono:
            ok("Abono (factura rectificativa) del shaker generado y contabilizado")

        titulo("Bloque 3 · Escenario D: venta en mostrador a un socio con pago en efectivo")
        so = self.pedido_venta("TPV-0001", "María García López", [("SUP-WHEY-1K", 1), ("ACC-TOA-MIC", 1)])
        nombre = self.leer("sale.order", [so], ["name"])[0]["name"]
        for p in self.albaranes(nombre):
            self.validar_albaran(p)
        fac = self.facturar_pedido(so)
        if fac:
            self.cobrar(fac, diario=self.diario("cash"))
        ok(f"{nombre}: entregado en el momento y cobrado en caja")
        self.resumen_logistica()

    def resumen_logistica(self):
        print("\n  Existencias después de los pedidos:")
        for codigo, nombre, *_ in D.PRODUCTOS:
            p = self.x("product.product", "search_read", [("default_code", "=", codigo)],
                       ["qty_available", "virtual_available"])[0]
            print(f"    {nombre:<40} disponible {p['qty_available']:>6.0f}   previsto {p['virtual_available']:>6.0f}")

    # ================================================================== BLOQUE 2 · FISCALIDAD
    def fiscal(self):
        self.anios_y_periodos()
        self.cuentas_nuevas()
        self.asientos()
        self.facturas_proveedor()
        self.facturas_cliente()
        self.informes_aeat()
        self.cerrar_2025_y_abrir_2026()
        self.reabrir_2025()

    def anios_y_periodos(self):
        titulo("Bloque 2 · Años fiscales y periodos mensuales")
        tipo = self.ref("account_fiscal_month.date_range_fiscal_month")
        meses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre",
                 "Octubre", "Noviembre", "Diciembre"]
        for anio in (2025, 2026, 2027):
            self.asegurar("account.fiscal.year", [("name", "=", f"Ejercicio {anio}")], {
                "name": f"Ejercicio {anio}", "date_from": f"{anio}-01-01", "date_to": f"{anio}-12-31",
                "company_id": self.empresa})
            for m in range(1, 13):
                fin = (date(anio + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).isoformat()
                self.asegurar("date.range", [("type_id", "=", tipo), ("date_start", "=", f"{anio}-{m:02d}-01")], {
                    "name": f"{anio}-{m:02d} {meses[m - 1]}", "type_id": tipo, "date_start": f"{anio}-{m:02d}-01",
                    "date_end": fin, "company_id": self.empresa})
            ok(f"Ejercicio {anio} con 12 periodos mensuales")

    def cuentas_nuevas(self):
        titulo("Bloque 2 · Cuentas nuevas a partir de otras existentes")
        for origen, codigo, nombre in [
                ("572000", "572001", "Banco, cuenta de cobro de cuotas de socios"),
                ("705000", "705001", "Prestaciones de servicios, cuotas de socios")]:
            if not self.uno("account.account", [("code", "=", codigo)]):
                self.x("account.account", "copy", self.cuenta(origen), {"code": codigo, "name": nombre})
            ok(f"{codigo} {nombre} (copiada de {origen})")
        # diario de banco propio para la cuenta nueva y uso de 705001 en los servicios
        self.asegurar("account.journal", [("code", "=", "BCUO")], {
            "name": "Banco cuotas", "code": "BCUO", "type": "bank", "default_account_id": self.cuenta("572001")},
            actualizar=False)
        servicios = self.buscar("product.template", [("type", "=", "service"), ("default_code", "like", "SRV-")])
        if servicios:
            self.x("product.template", "write", servicios, {"property_account_income_id": self.cuenta("705001")})
        ok("Diario «Banco cuotas» (BCUO) sobre la 572001; los servicios ingresan en la 705001")

    def asiento(self, ref, fecha, apuntes, diario=None):
        """apuntes: [(cuenta, debe, haber, concepto)]. Se identifica por la referencia para no duplicarlo."""
        mid = self.uno("account.move", [("ref", "=", ref), ("move_type", "=", "entry")])
        if not mid:
            mid = self.x("account.move", "create", {
                "move_type": "entry", "ref": ref, "date": fecha, "journal_id": diario or self.diario("general"),
                "line_ids": [(0, 0, {"account_id": self.cuenta(c), "debit": d, "credit": h, "name": n})
                             for c, d, h, n in apuntes]})
        if self.leer("account.move", [mid], ["state"])[0]["state"] == "draft":
            self.accion("account.move", "action_post", [mid])
        return self.leer("account.move", [mid], ["name"])[0]["name"]

    def asientos(self):
        titulo("Bloque 2 · Asientos contables y apuntes")
        hechos = [
            self.asiento("Constitución: aportación de los socios", "2025-01-02", [
                ("572000", 60000, 0, "Ingreso del capital en el banco"),
                ("100000", 0, 60000, "Capital social")]),
            self.asiento("Cobros de cuotas de socios 2025 (resumen anual)", "2025-12-30", [
                ("572001", 181500, 0, "Cobros por TPV y domiciliación"),
                ("705001", 0, 150000, "Cuotas de socios 2025"),
                ("477000", 0, 31500, "IVA repercutido 21 %")]),
            self.asiento("Alquiler y personal 2025 (resumen anual)", "2025-12-30", [
                ("621000", 24000, 0, "Alquiler del local"),
                ("640000", 72000, 0, "Sueldos y salarios"),
                ("642000", 21600, 0, "Seguridad Social a cargo de la empresa"),
                ("572000", 0, 117600, "Pagos por banco")]),
            self.asiento("Amortización de la maquinaria 2025", "2025-12-31", [
                ("681000", 1800, 0, "Dotación anual (10 %)"),
                ("281300", 0, 1800, "Amortización acumulada")]),
            self.asiento("Nómina de noviembre 2026", "2026-11-30", [
                ("640000", 6000, 0, "Sueldos brutos de noviembre"),
                ("642000", 1800, 0, "Seguridad Social empresa"),
                ("476000", 0, 2190, "Seguridad Social (empresa + trabajadores)"),
                ("475100", 0, 900, "Retenciones de IRPF"),
                ("465000", 0, 4710, "Neto a pagar a la plantilla")]),
        ]
        for n in hechos:
            ok(f"Asiento {n}")

    def factura(self, tipo, partner, ref, fecha, lineas):
        """lineas: [(concepto, cantidad, precio, impuesto, cuenta o None)]. Busca por referencia."""
        mid = self.uno("account.move", [("ref", "=", ref), ("move_type", "=", tipo)])
        if not mid:
            vals = {"move_type": tipo, "partner_id": self.uno("res.partner", [("name", "=", partner)]),
                    "ref": ref, "invoice_date": fecha, "date": fecha, "invoice_line_ids": []}
            for concepto, cant, precio, imp, cta in lineas:
                l = {"name": concepto, "quantity": cant, "price_unit": precio, "tax_ids": [(6, 0, [self.impuesto(imp)])]}
                if cta:
                    l["account_id"] = self.cuenta(cta)
                vals["invoice_line_ids"].append((0, 0, l))
            mid = self.x("account.move", "create", vals)
        if self.leer("account.move", [mid], ["state"])[0]["state"] == "draft":
            self.accion("account.move", "action_post", [mid])
        return mid

    def facturas_proveedor(self):
        titulo("Bloque 2 · Facturas de proveedor y un único pago para dos facturas")
        f2025 = self.factura("in_invoice", "FitEquip Iberia S.L.", "FE-2025-0087", "2025-02-10", [
            ("Equipamiento de sala: racks, barras y discos", 1, 18000, "p_iva21_bc", "213000")])
        self.cobrar([f2025], fecha="2025-03-10")
        f1 = self.factura("in_invoice", "NutriSport Distribuciones S.L.", "NS-2026-1101", "2026-11-05", [
            ("Barritas de proteínas (cajas de 24)", 20, 25.20, "p_iva10_bc", "600000"),
            ("Proteína whey 1 kg", 12, 17.50, "p_iva10_bc", "600000")])
        f2 = self.factura("in_invoice", "NutriSport Distribuciones S.L.", "NS-2026-1123", "2026-11-23", [
            ("Bebida isotónica limón (packs de 24)", 8, 14.40, "p_iva10_bc", "600000"),
            ("Bebida energética 250 ml (packs de 24)", 4, 18.00, "p_iva10_bc", "600000")])
        self.cobrar([f1, f2], fecha="2026-11-30")   # group_payment: un solo pago concilia las dos
        estados = self.leer("account.move", [f1, f2], ["name", "payment_state", "amount_total"])
        for e in estados:
            ok(f"{e['name']} NutriSport {e['amount_total']:.2f} € · {e['payment_state']}")
        pago = self.x("account.payment", "search_read", [("reconciled_bill_ids", "in", [f1])], ["name", "amount"])
        if pago:
            ok(f"Pago único {pago[0]['name']} de {pago[0]['amount']:.2f} € conciliado con las dos facturas")
        self.factura("in_invoice", "FitEquip Iberia S.L.", "FE-2026-0301", "2026-10-14", [
            ("Bicicletas de spinning", 4, 1250, "p_iva21_bc", "213000"),
            ("Esterillas y material de yoga", 1, 1700, "p_iva21_bc", "600000")])
        self.factura("in_invoice", "TexActive Textil S.L.", "TX-2026-0450", "2026-11-12", [
            ("Toallas y shakers con logotipo", 1, 1800, "p_iva21_bc", "600000")])
        self.factura("in_invoice", "Mantenimientos Clima Norte S.L.", "CN-2026-0118", "2026-11-28", [
            ("Revisión de climatización y filtros", 1, 950, "p_iva21_sc", "622000")])
        ok("Otras facturas de 2026: FitEquip (para el modelo 347), TexActive y mantenimiento")

    def facturas_cliente(self):
        titulo("Bloque 2 · Facturas de cliente de cuotas")
        f = self.factura("out_invoice", "Tecnologías Diagonal S.L.", "CONVENIO-TD-2026", "2026-10-01", [
            ("Convenio corporativo 2026: 20 cuotas anuales", 20, 399, "s_iva21s", "705001")])
        self.cobrar([f], fecha="2026-10-15", diario=self.diario("bank", "BCUO"))
        ok("Convenio de Tecnologías Diagonal facturado (7.980 € + IVA) y cobrado en «Banco cuotas»")

    def informes_aeat(self):
        titulo("Bloque 2 · Informes para la AEAT (303, 347 y libro registro de IVA)")
        comunes = {"company_id": self.empresa, "company_vat": D.EMPRESA["vat"][2:], "year": 2026,
                   "contact_name": "Elena Ruiz Navarro", "contact_phone": "931000100",
                   "contact_email": "administracion@gentefit.test", "statement_type": "N", "support_type": "T"}
        for modelo, periodo, nombre in [("l10n.es.aeat.mod303.report", "4T", "Modelo 303 · 4T 2026"),
                                        ("l10n.es.aeat.mod347.report", "0A", "Modelo 347 · 2026"),
                                        ("l10n.es.vat.book", "0A", "Libro registro de IVA · 2026")]:
            rid = self.uno(modelo, [("year", "=", 2026), ("period_type", "=", periodo)])
            if not rid:
                inicio, fin = ("2026-10-01", "2026-12-31") if periodo == "4T" else ("2026-01-01", "2026-12-31")
                vals = dict(comunes, period_type=periodo, date_start=inicio, date_end=fin)
                if modelo == "l10n.es.aeat.mod303.report":
                    vals.update(journal_id=self.diario("general"), counterpart_account_id=self.cuenta("475000"))
                rid = self.x(modelo, "create", vals)
            self.accion(modelo, "button_calculate", [rid])
            ok(f"{nombre} calculado (id {rid})")

    # ------------------------------------------------ cierre y apertura (OCA account_fiscal_year_closing)
    def plantilla_cierre(self):
        nombre = "PGC pymes: regularización, cierre y apertura"
        tid = self.uno("account.fiscalyear.closing.template", [("name", "=", nombre)])
        if tid:
            return tid
        return self.x("account.fiscalyear.closing.template", "create", {
            "name": nombre, "chart_template": "es_pymes", "check_draft_moves": True,
            "move_config_ids": [
                (0, 0, {"sequence": 1, "code": "RP", "name": "Asiento de regularización (pérdidas y ganancias)",
                        "move_type": "loss_profit", "move_date": "last_ending", "closing_type_default": "balance",
                        "mapping_ids": [(0, 0, {"name": "Gastos a resultados", "src_accounts": "6%", "dest_account": "129000"}),
                                        (0, 0, {"name": "Ingresos a resultados", "src_accounts": "7%", "dest_account": "129000"})]}),
                (0, 0, {"sequence": 2, "code": "CI", "name": "Asiento de cierre", "move_type": "closing",
                        "move_date": "last_ending", "closing_type_default": "balance",
                        "mapping_ids": [(0, 0, {"name": f"Grupo {g}", "src_accounts": f"{g}%"}) for g in "12345"],
                        "closing_type_ids": [(0, 0, {"account_type": "asset_receivable", "closing_type": "unreconciled"}),
                                             (0, 0, {"account_type": "liability_payable", "closing_type": "unreconciled"})]}),
                (0, 0, {"sequence": 3, "code": "AP", "name": "Asiento de apertura", "move_type": "opening",
                        "move_date": "first_opening", "inverse": "CI", "closing_type_default": "balance"}),
            ]})

    def cierre(self, anio, con_apertura=True):
        """Crea el cierre del ejercicio `anio` copiando la plantilla (lo que hace el formulario al elegirla)."""
        tid = self.plantilla_cierre()
        fid = self.uno("account.fiscalyear.closing", [("year", "=", anio)])
        if not fid:
            fin, apertura = date(anio, 12, 31), date(anio + 1, 1, 1)
            configs = []
            for c in self.x("account.fiscalyear.closing.config.template", "search_read",
                            [("template_id", "=", tid)], [], order="sequence"):
                mapeos = self.x("account.fiscalyear.closing.mapping.template", "search_read",
                                [("template_config_id", "=", c["id"])], ["name", "src_accounts", "dest_account"])
                tipos = self.x("account.fiscalyear.closing.type.template", "search_read",
                               [("template_config_id", "=", c["id"])], ["account_type", "closing_type"])
                configs.append((0, 0, {
                    "enabled": True, "name": c["name"], "sequence": c["sequence"], "code": c["code"],
                    "inverse": c["inverse"], "move_type": c["move_type"],
                    "date": (fin if c["move_date"] == "last_ending" else apertura).isoformat(),
                    "journal_id": self.diario("general"), "closing_type_default": c["closing_type_default"],
                    "mapping_ids": [(0, 0, {"name": m["name"], "src_accounts": m["src_accounts"],
                                            "dest_account_id": m["dest_account"] and self.cuenta(m["dest_account"])})
                                    for m in mapeos],
                    "closing_type_ids": [(0, 0, {"account_type": t["account_type"], "closing_type": t["closing_type"]})
                                         for t in tipos]}))
            fid = self.x("account.fiscalyear.closing", "create", {
                "name": f"Cierre del ejercicio {anio}", "year": anio, "company_id": self.empresa,
                "closing_template_id": tid, "check_draft_moves": True,
                "date_start": f"{anio}-01-01", "date_end": fin.isoformat(), "date_opening": apertura.isoformat(),
                "move_config_ids": configs})
        estado = self.leer("account.fiscalyear.closing", [fid], ["state"])[0]["state"]
        if estado == "cancelled":
            self.accion("account.fiscalyear.closing", "button_recover", [fid])
            estado = "draft"
        if estado == "draft":
            apertura = self.uno("account.fiscalyear.closing.config", [("fyc_id", "=", fid), ("code", "=", "AP")])
            self.x("account.fiscalyear.closing.config", "write", [apertura], {"enabled": con_apertura})
            self.accion("account.fiscalyear.closing", "button_calculate", [fid])
            self.accion("account.fiscalyear.closing", "button_post", [fid])
        movs = self.x("account.move", "search_read", [("fyc_id", "=", fid)], ["name", "ref", "date", "amount_total"])
        for m in movs:
            ok(f"{m['date']} {m['name']:<18} {m['ref']:<48} {m['amount_total']:>12,.2f} €")
        return fid

    def bloquear(self, fecha):
        """Fecha de bloqueo para todos los usuarios (asistente OCA account_lock_date_update)."""
        wiz = self.x("account.update.lock_date", "create", {"company_id": self.empresa, "fiscalyear_lock_date": fecha})
        self.accion("account.update.lock_date", "execute", [wiz])

    def cerrar_2025_y_abrir_2026(self):
        titulo("Bloque 2 · Cierre del ejercicio 2025 y apertura del 2026")
        self.cierre(2025, con_apertura=True)
        self.bloquear("2025-12-31")
        ok("Ejercicio 2025 bloqueado a 31/12/2025; 2026 abierto con su asiento de apertura")

    def reabrir_2025(self):
        titulo("Bloque 2 · Reapertura del ejercicio 2025")
        self.bloquear(False)
        fid = self.uno("account.fiscalyear.closing", [("year", "=", 2025)])
        if self.leer("account.fiscalyear.closing", [fid], ["state"])[0]["state"] != "cancelled":
            self.accion("account.fiscalyear.closing", "button_cancel", [fid])
        ok("Bloqueo quitado y asientos de regularización, cierre y apertura anulados: 2025 vuelve a estar abierto")

    def cierres(self):
        titulo("Bloque 2 · Cierre manual de los periodos de 2025")
        for m in range(1, 12):
            fin = (date(2025, m + 1, 1) - timedelta(days=1)).isoformat()
            self.bloquear(fin)
            ok(f"Periodo 2025-{m:02d} cerrado (bloqueo a {fin})")
        titulo("Bloque 2 · Nuevo cierre de 2025 SIN apertura de un ejercicio nuevo")
        self.cierre(2025, con_apertura=False)
        self.bloquear("2025-12-31")
        ok("Diciembre y el ejercicio 2025 cerrados (bloqueo a 31/12/2025). No se ha generado asiento de apertura.")

    # ================================================================== RESUMEN
    def resumen(self):
        titulo("Resumen de lo cargado")
        for etiqueta, modelo, dominio in [
                ("Usuarios internos", "res.users", [("share", "=", False)]),
                ("Empleados", "hr.employee", []),
                ("Categorías de contacto", "res.partner.category", []),
                ("Proveedores", "res.partner", [("supplier_rank", ">", 0)]),
                ("Clientes", "res.partner", [("customer_rank", ">", 0)]),
                ("Categorías de producto", "product.category", []),
                ("Productos", "product.template", []),
                ("Sesiones", "gentefit.sesion", []),
                ("Reservas", "gentefit.reserva", []),
                ("Pedidos de venta", "sale.order", []),
                ("Pedidos de compra", "purchase.order", []),
                ("Albaranes", "stock.picking", []),
                ("Facturas y abonos", "account.move", [("move_type", "!=", "entry")]),
                ("Asientos", "account.move", [("move_type", "=", "entry")]),
                ("Años fiscales", "account.fiscal.year", []),
                ("Periodos mensuales", "date.range", [])]:
            print(f"  {etiqueta:<24} {self.x(modelo, 'search_count', dominio):>5}")
        emp = self.leer("res.company", [self.empresa], ["fiscalyear_lock_date", "chart_template"])[0]
        print(f"  Plan contable: {emp['chart_template']} · bloqueo de ejercicio: {emp['fiscalyear_lock_date'] or 'ninguno'}")


PASOS = {
    "modulos": ["modulos"],
    "config": ["config"],
    "pedido": ["pedido"],
    "fiscal": ["fiscal"],
    "cierres": ["cierres"],
    "resumen": ["resumen"],
    "todo": ["modulos", "config", "pedido", "fiscal", "resumen"],
}


def main():
    paso = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if paso not in PASOS:
        print(__doc__)
        return 2
    odoo = conectar_o_salir()
    carga = Carga(odoo)
    try:
        for metodo in PASOS[paso]:
            getattr(carga, metodo)()
    except (RuntimeError, xmlrpc.client.Fault) as ex:
        texto = ex.faultString.strip().splitlines()[-1] if isinstance(ex, xmlrpc.client.Fault) else str(ex)
        print(f"\nERROR: {texto}", file=sys.stderr)
        return 1
    print("\nHecho.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
