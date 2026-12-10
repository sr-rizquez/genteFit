using System.Security.Claims;
using GenteFit.Datos;
using GenteFit.Negocio.Servicios;
using GenteFit.Web.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace GenteFit.Web.Controllers;

/// <summary>
/// Producto 4: exportación de lotes para Odoo desde la web (pantalla "Intercambio Odoo").
/// La lógica es la de ServicioIntercambio, la misma que usa la Demo de consola: genera el XML
/// (validado con xml/esquema/gentefit_intercambio.xsd) y registra el lote en lote_intercambio.
/// Por defecto escribe en xml/salida, que es donde lo busca odoo/intercambio.py para cargarlo en Odoo.
/// </summary>
[Authorize(Roles = "ADMINISTRADOR")]
public class IntercambioController : Controller
{
    private readonly ServicioIntercambio _servicio;
    private readonly ServicioPuenteOdoo _odoo;
    private readonly IConfiguration _configuracion;
    private readonly IWebHostEnvironment _entorno;
    private readonly ILogger<IntercambioController> _log;

    public IntercambioController(ServicioIntercambio servicio, ServicioPuenteOdoo odoo, IConfiguration configuracion,
        IWebHostEnvironment entorno, ILogger<IntercambioController> log)
    {
        _servicio = servicio;
        _odoo = odoo;
        _configuracion = configuracion;
        _entorno = entorno;
        _log = log;
    }

    // ---------- Parámetros de conexión con Odoo (odoo/.env) ----------

    [HttpGet]
    public IActionResult Parametros()
    {
        var r = _odoo.Parametros();
        if (!r.Ok)
            TempData["Error"] = r.Error;
        return View(new ParametrosOdooViewModel
        {
            Url = r.Texto("ODOO_URL"),
            BaseDatos = r.Texto("ODOO_DB"),
            Usuario = r.Texto("ODOO_USER"),
            HayClave = r.Si("clave_configurada")
        });
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public IActionResult Parametros(ParametrosOdooViewModel modelo)
    {
        if (!modelo.HayClave && string.IsNullOrWhiteSpace(modelo.ClaveNueva))
            ModelState.AddModelError(nameof(modelo.ClaveNueva), "Todavía no hay ninguna clave guardada: escribe la clave API de Odoo.");
        if (!ModelState.IsValid)
            return View(modelo);

        var r = _odoo.GuardarParametros(modelo.Url, modelo.BaseDatos, modelo.Usuario, modelo.ClaveNueva);
        if (!r.Ok)
        {
            ModelState.AddModelError("", r.Error ?? "No se han podido guardar los parámetros.");
            return View(modelo);
        }

        _log.LogInformation("Parámetros de Odoo cambiados por {Usuario}: {Url}, base de datos {Bd}",
            User.Identity?.Name, modelo.Url, modelo.BaseDatos);
        if (r.Conexion() is string conexion)
            TempData["Mensaje"] = $"Parámetros guardados. Conexión correcta: {conexion}.";
        else
            TempData["Error"] = $"Parámetros guardados, pero no se puede conectar con Odoo. {r.Aviso}";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public IActionResult Probar()
    {
        var r = _odoo.ProbarConexion();
        if (r.Ok && r.Conexion() is string conexion)
            TempData["Mensaje"] = $"Conexión correcta: {conexion}.";
        else
            TempData["Error"] = $"No se puede conectar con Odoo. {r.Error}";
        return RedirectToAction(nameof(Index));
    }

    [HttpGet]
    public IActionResult Index() =>
        Pantalla(new IntercambioViewModel { Carpeta = CarpetaPorDefecto() });

    [HttpPost]
    [ValidateAntiForgeryToken]
    public IActionResult Exportar(IntercambioViewModel modelo)
    {
        if (modelo.Tipo is not (TipoLote.CLIENTES or TipoLote.ACTIVIDADES))
            ModelState.AddModelError(nameof(modelo.Tipo), "Solo se pueden exportar clientes o actividades.");
        if (!ModelState.IsValid)
            return Pantalla(modelo);

        string carpeta = modelo.Carpeta.Trim();
        try
        {
            int idUsuario = int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);
            var lote = modelo.Tipo == TipoLote.CLIENTES
                ? _servicio.ExportarClientes(carpeta, idUsuario)
                : _servicio.ExportarActividades(carpeta, idUsuario);

            _log.LogInformation("Lote {Codigo} exportado por {Usuario}: {Registros} registros en {Carpeta}",
                lote.Codigo, User.Identity?.Name, lote.NumRegistros, carpeta);

            string que = modelo.Tipo == TipoLote.CLIENTES ? "clientes" : "actividades";
            TempData["Mensaje"] = $"Lote {lote.Codigo} generado: {lote.NumRegistros} {que} en {Path.Combine(carpeta, Path.GetFileName(lote.RutaFichero))}. "
                                  + "Para cargarlo en Odoo, abrid odoo/intercambio y elegid «Cargar un lote en Odoo».";
            TempData["UltimoLote"] = lote.Id;
            TempData["CarpetaLote"] = carpeta;
            if (_servicio.Descartados.Count > 0)
                TempData["Descartados"] = string.Join("\n", _servicio.Descartados);
            return RedirectToAction(nameof(Index));
        }
        catch (Exception ex) when (ex is GenteFitException and not BaseDatosException { Codigo: "BD-01" }
                                   || ex is ArgumentException or NotSupportedException)
        {
            // X-04 (no se puede escribir), X-06 (esquema), ruta no válida... Si cae la base de
            // datos (BD-01), el error sigue hacia el filtro global y sale la pantalla de siempre.
            string codigo = ex is GenteFitException g ? $"[{g.Codigo}] " : "[X-04] ";
            string mensaje = ex is GenteFitException ? ex.Message : $"La carpeta «{carpeta}» no es una ruta válida.";
            ModelState.AddModelError("", codigo + mensaje);
            return Pantalla(modelo);
        }
    }

    // Descarga el XML de un lote. La ruta guardada es relativa a la carpeta xml (salida/fichero.xml).
    [HttpGet]
    public IActionResult Descargar(int id, string? carpeta)
    {
        var lote = _servicio.UltimosLotes(100).FirstOrDefault(l => l.Id == id);
        if (lote is null)
            return NotFound();

        string nombre = Path.GetFileName(lote.RutaFichero);
        var candidatas = new[] { carpeta, CarpetaPorDefecto() }
            .Where(c => !string.IsNullOrWhiteSpace(c))
            .Select(c => Path.Combine(Path.GetFullPath(c!), nombre));
        string? ruta = candidatas.FirstOrDefault(System.IO.File.Exists);

        if (ruta is null)
        {
            TempData["Error"] = $"[X-01] El fichero {nombre} del lote {lote.Codigo} ya no está en la carpeta de salida.";
            return RedirectToAction(nameof(Index));
        }
        return PhysicalFile(ruta, "application/xml", nombre);
    }

    private IActionResult Pantalla(IntercambioViewModel modelo)
    {
        modelo.Lotes = _servicio.UltimosLotes();
        return View("Index", modelo);
    }

    /// <summary>
    /// Carpeta de salida por defecto: Intercambio:CarpetaSalida (appsettings.json o la variable
    /// Intercambio__CarpetaSalida) o, si no, xml/salida del repositorio, la misma que usan la Demo
    /// y los scripts de Python. Si la web se ha publicado fuera del repositorio, Documentos/GenteFit/xml/salida.
    /// </summary>
    private string CarpetaPorDefecto()
    {
        string? configurada = _configuracion["Intercambio:CarpetaSalida"];
        if (!string.IsNullOrWhiteSpace(configurada))
            return configurada;

        var carpeta = new DirectoryInfo(_entorno.ContentRootPath);
        while (carpeta != null && !Directory.Exists(Path.Combine(carpeta.FullName, "xml")))
            carpeta = carpeta.Parent;
        if (carpeta != null)
            return Path.Combine(carpeta.FullName, "xml", "salida");

        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "GenteFit", "xml", "salida");
    }
}
