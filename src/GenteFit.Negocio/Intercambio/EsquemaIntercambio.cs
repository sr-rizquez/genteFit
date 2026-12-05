using System.Reflection;
using System.Text.RegularExpressions;
using System.Xml;
using System.Xml.Linq;
using System.Xml.Schema;
using GenteFit.Datos;

namespace GenteFit.Negocio.Intercambio;

/// <summary>
/// Validación de los ficheros de intercambio con Odoo contra xml/esquema/gentefit_intercambio.xsd
/// (incrustado en GenteFit.Negocio). Se usa al exportar: lo que sale de la app siempre cumple el
/// esquema. También sirve para comprobar un fichero que llega de Odoo antes de importarlo.
/// </summary>
public static class EsquemaIntercambio
{
    public const string Recurso = "GenteFit.Negocio.gentefit_intercambio.xsd";

    private static readonly Lazy<XmlSchemaSet> _esquema = new(() =>
    {
        using var flujo = Assembly.GetExecutingAssembly().GetManifestResourceStream(Recurso)
            ?? throw new InvalidOperationException($"No se encuentra el recurso {Recurso}.");
        var conjunto = new XmlSchemaSet();
        using var lector = XmlReader.Create(flujo);
        conjunto.Add(null, lector);
        conjunto.Compile();
        return conjunto;
    });

    public static XmlSchemaSet Esquema => _esquema.Value;

    /// <summary>
    /// Valida un documento y devuelve sus errores. Cada error indica el registro al que pertenece
    /// (el elemento cliente o actividad), o null si el error está en la raíz del fichero.
    /// </summary>
    public static List<ErrorEsquema> Errores(XDocument documento)
    {
        var errores = new List<ErrorEsquema>();
        documento.Validate(Esquema, (origen, e) => errores.Add(Describir(origen as XObject, e)));
        return errores;
    }

    /// <summary>Lanza X-06 con los primeros errores si el documento no cumple el esquema.</summary>
    public static void Validar(XDocument documento, string nombreFichero)
    {
        var errores = Errores(documento);
        if (errores.Count > 0)
            throw new GenteFitException("X-06",
                $"El fichero {nombreFichero} no cumple el esquema gentefit_intercambio.xsd: "
                + string.Join(" · ", errores.Take(3).Select(e => e.Mensaje))
                + (errores.Count > 3 ? $" (y {errores.Count - 3} errores más)" : ""));
    }

    /// <summary>
    /// Lee y valida un fichero (por ejemplo, el que genera odoo/odoo_a_app.py). No admite DTD,
    /// así que un fichero con entidades externas (XXE) se rechaza al leerlo.
    /// </summary>
    public static List<ErrorEsquema> ErroresFichero(string ruta)
    {
        XDocument documento;
        try
        {
            using var lector = XmlReader.Create(ruta, new XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit });
            documento = XDocument.Load(lector, LoadOptions.SetLineInfo);
        }
        catch (XmlException ex)
        {
            return [new ErrorEsquema(null, $"línea {ex.LineNumber}: el XML está mal formado o tiene DTD ({ex.Message})")];
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return [new ErrorEsquema(null, $"no se puede leer el fichero: {ex.Message}")];
        }
        return Errores(documento);
    }

    // Traduce el error del validador a un texto para el usuario, en castellano y con el dato que falla
    private static ErrorEsquema Describir(XObject? origen, ValidationEventArgs e)
    {
        var registro = origen?.AncestorsAndSelfElements().FirstOrDefault(x => x.Name == "cliente" || x.Name == "actividad");
        string quien = registro is null ? "" : $"{registro.Name} {Identificador(registro)}: ";
        int linea = origen is IXmlLineInfo info && info.HasLineInfo() ? info.LineNumber : 0;
        string donde = linea > 0 ? $"línea {linea}, " : "";

        // "has invalid child element" / "has incomplete content": falta un campo o está fuera de orden
        var esperado = Regex.Match(e.Message, @"(?:List of possible elements expected|Lista de elementos posibles esperados): (.+?)\.?$");
        string detalle = origen switch
        {
            XElement el when esperado.Success && registro is not null =>
                $"falta el campo {esperado.Groups[1].Value.Replace("'", "")} o los campos no están en el orden del esquema",
            XAttribute a => $"el atributo {a.Name} «{a.Value}» no tiene un valor válido",
            XElement el when el == registro =>
                "le falta algún dato obligatorio o tiene uno que no corresponde (o en otro orden)",
            XElement el when !el.HasElements => $"el campo {el.Name} «{Recortar(el.Value)}» no tiene un valor válido",
            XElement el when el.Parent is null => $"la raíz <{el.Name}> no es válida",
            _ => e.Message
        };
        // Solo el texto en castellano: el mensaje técnico del validador (en inglés) no ayuda al usuario
        return new ErrorEsquema(registro, $"{donde}{quien}{detalle}.");
    }

    private static string Identificador(XElement registro) =>
        (string?)registro.Attribute("dni") ?? (string?)registro.Attribute("codigo") ?? "(sin identificador)";

    private static string Recortar(string texto) => texto.Length > 40 ? texto[..40] + "…" : texto;

    private static IEnumerable<XElement> AncestorsAndSelfElements(this XObject objeto) => objeto switch
    {
        XElement e => e.AncestorsAndSelf(),
        XAttribute a when a.Parent is not null => a.Parent.AncestorsAndSelf(),
        _ => objeto.Parent?.AncestorsAndSelf() ?? []
    };
}

/// <summary>Un error de validación: el registro afectado (null si es de la raíz) y el mensaje.</summary>
public record ErrorEsquema(XElement? Registro, string Mensaje);
