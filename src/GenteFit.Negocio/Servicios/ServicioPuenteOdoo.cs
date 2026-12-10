using System.ComponentModel;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace GenteFit.Negocio.Servicios;

/// <summary>
/// Producto 4: la web consulta y cambia los parámetros de conexión con Odoo a través de
/// odoo/puente_web.py. La conexión y el fichero odoo/.env siguen en Python (conexion_odoo.py),
/// que es lo mismo que usan el menú intercambio.py y los scripts de carga. Así no hay dos versiones.
/// La web lanza el script con una orden y lee la última línea de la salida, que es un JSON.
/// (Enfoque adaptado del que propuso Argos para su versión de la pantalla.)
/// </summary>
public class ServicioPuenteOdoo
{
    private static readonly TimeSpan Limite = TimeSpan.FromSeconds(60);
    private readonly string? _raiz;   // carpeta del proyecto que contiene odoo/puente_web.py

    public ServicioPuenteOdoo(string? raizProyecto)
    {
        _raiz = raizProyecto;
    }

    /// <summary>Sube desde <paramref name="desde"/> hasta encontrar la carpeta odoo/ con el puente. Null si no está.</summary>
    public static string? BuscarRaiz(string desde)
    {
        var carpeta = new DirectoryInfo(desde);
        while (carpeta != null && !File.Exists(Path.Combine(carpeta.FullName, "odoo", "puente_web.py")))
            carpeta = carpeta.Parent;
        return carpeta?.FullName;
    }

    public RespuestaPuente ProbarConexion() => Ejecutar("probar", null);

    public RespuestaPuente Parametros() => Ejecutar("parametros", null);

    /// <summary>Guarda los parámetros en odoo/.env y prueba la conexión. Clave vacía = se mantiene la que había.</summary>
    public RespuestaPuente GuardarParametros(string url, string baseDatos, string usuario, string? clave)
    {
        // La clave va por la entrada estándar y no como argumento: así no aparece en la lista de procesos.
        var datos = new JsonObject
        {
            ["ODOO_URL"] = url.Trim(),
            ["ODOO_DB"] = baseDatos.Trim(),
            ["ODOO_USER"] = usuario.Trim(),
            ["ODOO_KEY"] = clave?.Trim() ?? ""
        };
        return Ejecutar("guardar-parametros", datos.ToJsonString());
    }

    private RespuestaPuente Ejecutar(string orden, string? entrada)
    {
        if (_raiz is null)
            return RespuestaPuente.Fallo("No se encuentra la carpeta odoo/ del proyecto (falta odoo/puente_web.py).");

        string carpetaOdoo = Path.Combine(_raiz, "odoo");
        var inicio = new ProcessStartInfo(Python())
        {
            WorkingDirectory = carpetaOdoo,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        // ArgumentList: cada argumento va por separado, sin problemas de comillas ni inyección.
        inicio.ArgumentList.Add(Path.Combine(carpetaOdoo, "puente_web.py"));
        inicio.ArgumentList.Add(orden);
        inicio.Environment["PYTHONIOENCODING"] = "utf-8";

        try
        {
            using var proceso = Process.Start(inicio)!;
            proceso.StandardInput.Write(entrada ?? "");
            proceso.StandardInput.Close();
            var salida = proceso.StandardOutput.ReadToEndAsync();
            var errores = proceso.StandardError.ReadToEndAsync();
            if (!proceso.WaitForExit(Limite))
            {
                proceso.Kill(entireProcessTree: true);
                return RespuestaPuente.Fallo("Odoo tarda demasiado en responder. Comprobad que está arrancado y volved a intentarlo.");
            }

            string linea = salida.Result.Trim().Split('\n').LastOrDefault()?.Trim() ?? "";
            if (linea.StartsWith('{'))
                return RespuestaPuente.Desde(JsonNode.Parse(linea)!.AsObject());

            string detalle = errores.Result.Trim().Split('\n').LastOrDefault() ?? "sin detalle";
            if (detalle.Contains("defusedxml") || detalle.Contains("ModuleNotFoundError"))
                detalle = "falta una librería de Python. Ejecutad el instalador (odoo/instalar.bat o instalar.sh).";
            return RespuestaPuente.Fallo($"El script de Python no ha devuelto un resultado: {detalle}");
        }
        catch (Win32Exception)
        {
            return RespuestaPuente.Fallo("No se encuentra Python. Ejecutad el instalador del intercambio " +
                "(odoo/instalar.bat o instalar.sh), que crea el entorno .venv con lo necesario.");
        }
        catch (JsonException)
        {
            return RespuestaPuente.Fallo("El script de Python ha devuelto una respuesta que no se entiende.");
        }
    }

    // El Python del entorno .venv que crea el instalador; si no existe, el del sistema.
    private string Python()
    {
        string venv = OperatingSystem.IsWindows()
            ? Path.Combine(_raiz!, ".venv", "Scripts", "python.exe")
            : Path.Combine(_raiz!, ".venv", "bin", "python");
        if (File.Exists(venv))
            return venv;
        return OperatingSystem.IsWindows() ? "py" : "python3";
    }
}

/// <summary>Respuesta del puente: Ok, Error y los datos que devuelva cada orden.</summary>
public class RespuestaPuente
{
    public bool Ok { get; init; }
    public string? Error { get; init; }
    public JsonObject Datos { get; init; } = [];

    public static RespuestaPuente Fallo(string error) => new() { Ok = false, Error = error };

    public static RespuestaPuente Desde(JsonObject json) => new()
    {
        Ok = json["ok"]?.GetValue<bool>() == true,
        Error = json["error"]?.GetValue<string>(),
        Datos = json
    };

    public string Texto(string clave) => Datos[clave]?.ToString() ?? "";

    public bool Si(string clave) => Datos[clave] is JsonValue v && v.TryGetValue(out bool b) && b;

    /// <summary>Aviso de conexión al guardar (los parámetros se guardan aunque Odoo no responda).</summary>
    public string? Aviso => Datos["aviso"]?.ToString();

    /// <summary>"Odoo 18.0 · base de datos «gentefit» · usuario admin", o null si no hay conexión.</summary>
    public string? Conexion() =>
        Datos["conexion"] is JsonObject c
            ? $"Odoo {c["version"]} · base de datos «{c["db"]}» · usuario {c["usuario"]}"
            : null;
}
