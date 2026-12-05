using System.Xml.Linq;
using GenteFit.Datos;
using GenteFit.Negocio.Intercambio;
using Microsoft.EntityFrameworkCore;

namespace GenteFit.Negocio.Servicios;

/// <summary>
/// Exporta datos de GenteFit a XML para intercambiarlos con el ERP (Odoo, Producto 4).
/// Cada exportación genera un fichero con un código único y queda registrada en la tabla
/// lote_intercambio: qué se exportó, cuándo, cuántos registros, en qué fichero y quién lo hizo.
/// Los scripts de Python de la carpeta odoo/ leen estos ficheros y los pasan a Odoo.
/// </summary>
public class ServicioIntercambio
{
    private readonly GenteFitContext _context;

    public ServicioIntercambio(GenteFitContext context)
    {
        _context = context;
    }

    /// <summary>
    /// Registros que la última exportación ha dejado fuera porque no cumplen el esquema
    /// xml/esquema/gentefit_intercambio.xsd (por ejemplo, un DNI mal escrito en la web), con el motivo.
    /// </summary>
    public IReadOnlyList<string> Descartados { get; private set; } = [];

    /// <summary>Exporta todos los clientes a salida/clientes_CLI-aaaammdd-hhmmss.xml.</summary>
    public LoteIntercambio ExportarClientes(string carpetaSalida, int idUsuario)
    {
        var clientes = _context.Clientes.AsNoTracking().OrderBy(c => c.Id).ToList();

        // XDocument escapa solo los caracteres especiales (&, <, >...): acentos y apóstrofes se guardan tal cual.
        var raiz = new XElement("clientes",
            clientes.Select(c => new XElement("cliente",
                new XAttribute("dni", c.Dni),
                new XElement("nombre", c.Nombre),
                new XElement("apellidos", c.Apellidos),
                new XElement("email", c.Email),
                c.Telefono is null ? null : new XElement("telefono", c.Telefono),
                new XElement("fechaAlta", c.FechaAlta.ToString("yyyy-MM-dd")),
                c.FechaBaja is null ? null : new XElement("fechaBaja", c.FechaBaja.Value.ToString("yyyy-MM-dd")),
                new XElement("activo", c.Activo))));

        DateTime desde = clientes.Count > 0 ? clientes.Min(c => c.FechaAlta) : DateTime.Today;
        return GuardarLote(TipoLote.CLIENTES, "CLI", "clientes", raiz, clientes.Count, desde, carpetaSalida, idUsuario);
    }

    /// <summary>Exporta todas las actividades a salida/actividades_ACT-aaaammdd-hhmmss.xml.</summary>
    public LoteIntercambio ExportarActividades(string carpetaSalida, int idUsuario)
    {
        var actividades = _context.Actividades.AsNoTracking().OrderBy(a => a.Id).ToList();

        var raiz = new XElement("actividades",
            actividades.Select(a => new XElement("actividad",
                new XAttribute("codigo", CodigoActividad(a.Id)),
                new XElement("nombre", a.Nombre),
                new XElement("tipo", a.Tipo),
                new XElement("intensidad", a.Intensidad),
                new XElement("duracionMinutos", a.DuracionMinutos),
                a.Descripcion is null ? null : new XElement("descripcion", a.Descripcion),
                new XElement("activa", a.Activa))));

        return GuardarLote(TipoLote.ACTIVIDADES, "ACT", "actividades", raiz, actividades.Count,
            DateTime.Today, carpetaSalida, idUsuario);
    }

    /// <summary>Código estable de una actividad en el intercambio. En Odoo se guarda como referencia interna del producto.</summary>
    public static string CodigoActividad(int id) => $"GF-ACT-{id:D4}";

    /// <summary>Últimos lotes generados, del más reciente al más antiguo.</summary>
    public List<LoteIntercambio> UltimosLotes(int cuantos = 10) =>
        _context.Lotes.AsNoTracking()
            .Include(l => l.Usuario)
            .OrderByDescending(l => l.FechaGeneracion)
            .Take(cuantos)
            .ToList();

    /// <summary>
    /// Usuario que firma los lotes cuando no hay sesión iniciada (por ejemplo, desde la Demo de consola):
    /// el primer administrador o encargado activo.
    /// </summary>
    public int IdUsuarioResponsable()
    {
        var usuario = _context.Usuarios.AsNoTracking()
            .Where(u => u.Activo && (u.Rol == Rol.ADMINISTRADOR || u.Rol == Rol.ENCARGADO))
            .OrderBy(u => u.Rol).ThenBy(u => u.Id)
            .FirstOrDefault();

        return usuario?.Id ?? throw new GenteFitException("X-05",
            "No hay ningún administrador ni encargado activo para registrar el lote. " +
            "Arranca antes la web una vez: crea el administrador inicial.");
    }

    // Escribe el XML y registra el lote. Si no se puede registrar el lote, se borra el fichero
    // para que nunca quede un XML exportado sin su registro (y al revés).
    private LoteIntercambio GuardarLote(TipoLote tipo, string prefijo, string nombre, XElement raiz,
        int numRegistros, DateTime desde, string carpetaSalida, int idUsuario)
    {
        DateTime ahora = DateTime.Now;
        string codigo = $"{prefijo}-{ahora:yyyyMMdd-HHmmss}";
        raiz.ReplaceAttributes(
            new XAttribute("lote", codigo),
            new XAttribute("exportado", ahora.ToString("s")),
            new XAttribute("total", numRegistros));
        var documento = new XDocument(new XDeclaration("1.0", "utf-8", null), raiz);

        // Producto 4: el fichero tiene que cumplir el esquema. Los registros que no lo cumplen
        // (datos que la web admite pero Odoo no, como un DNI mal escrito) se quitan del lote y se
        // avisa de cada uno; los demás se exportan. Si falla la raíz, no se exporta nada (X-06).
        var errores = EsquemaIntercambio.Errores(documento);
        var malos = errores.Where(e => e.Registro is not null).GroupBy(e => e.Registro!).ToList();
        foreach (var grupo in malos)
            grupo.Key.Remove();
        Descartados = malos.Select(g => g.First().Mensaje).ToList();
        numRegistros = raiz.Elements().Count();
        raiz.SetAttributeValue("total", numRegistros);
        EsquemaIntercambio.Validar(documento, $"{nombre}_{codigo}.xml");

        string fichero = $"{nombre}_{codigo}.xml";
        string ruta = Path.Combine(carpetaSalida, fichero);
        try
        {
            Directory.CreateDirectory(carpetaSalida);
            documento.Save(ruta);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            throw new GenteFitException("X-04", $"No se puede escribir el fichero {ruta}: {ex.Message}", ex);
        }

        var lote = new LoteIntercambio
        {
            Codigo = codigo,
            Tipo = tipo,
            FechaDesde = desde.Date,
            FechaHasta = ahora.Date,
            FechaGeneracion = ahora,
            // Ruta relativa a la carpeta xml/ (cabe de sobra en los 260 caracteres de la columna)
            RutaFichero = Path.Combine(Path.GetFileName(Path.TrimEndingDirectorySeparator(carpetaSalida)), fichero),
            NumRegistros = numRegistros,
            IdUsuario = idUsuario
        };

        _context.Lotes.Add(lote);
        try
        {
            _context.SaveChanges();
        }
        catch
        {
            _context.Entry(lote).State = EntityState.Detached;
            File.Delete(ruta);
            throw;
        }
        return lote;
    }
}
