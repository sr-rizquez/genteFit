using System.Xml.Linq;
using GenteFit.Datos;
using GenteFit.Negocio.Intercambio;
using GenteFit.Negocio.Servicios;
using Microsoft.EntityFrameworkCore;
using Xunit;

namespace GenteFit.Pruebas;

// Producto 4: esquema XML del intercambio con Odoo (xml/esquema/gentefit_intercambio.xsd)
// y su uso en ServicioIntercambio al exportar.
public class PruebasEsquemaIntercambio : IDisposable
{
    private readonly GenteFitContext _context;
    private readonly ServicioIntercambio _servicio;
    private readonly string _carpeta = Path.Combine(Path.GetTempPath(), "GenteFitEsquema", Guid.NewGuid().ToString("N"));

    public PruebasEsquemaIntercambio()
    {
        var opciones = new DbContextOptionsBuilder<GenteFitContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;
        _context = new GenteFitContext(opciones);
        _servicio = new ServicioIntercambio(_context);
    }

    public void Dispose()
    {
        if (Directory.Exists(_carpeta))
            Directory.Delete(_carpeta, recursive: true);
        _context.Dispose();
    }

    private void AnyadirClientes(params Cliente[] clientes)
    {
        _context.Clientes.AddRange(clientes);
        _context.SaveChanges();
    }

    private static Cliente Cliente(string dni, string email, string? telefono = null) => new()
    {
        Dni = dni, Nombre = "Àngels", Apellidos = "D'Alòs Núñez", Email = email,
        Telefono = telefono, FechaAlta = new DateTime(2026, 11, 20)
    };

    private string RutaCompleta(LoteIntercambio lote) =>
        Path.Combine(Path.GetDirectoryName(_carpeta)!, lote.RutaFichero);

    // ------------------------------------------------------------ exportación

    [Fact]
    public void ExportarClientes_GeneraUnFicheroQueCumpleElEsquema()
    {
        AnyadirClientes(Cliente("11111111H", "angels@gentefit.test", "600 111 111"),
                        Cliente("X1234567L", "nie@gentefit.test", "(93) 555-12-12"));

        var lote = _servicio.ExportarClientes(_carpeta, idUsuario: 1);

        var documento = XDocument.Load(RutaCompleta(lote));
        Assert.Empty(EsquemaIntercambio.Errores(documento));
        Assert.Empty(_servicio.Descartados);
        Assert.Equal(2, lote.NumRegistros);
        Assert.Equal("2", (string?)documento.Root!.Attribute("total"));
        Assert.Matches(@"^CLI-\d{8}-\d{6}$", lote.Codigo);
    }

    [Fact]
    public void ExportarActividades_GeneraUnFicheroQueCumpleElEsquema()
    {
        _context.Actividades.AddRange(
            new Actividad { Nombre = "Yoga", Tipo = TipoActividad.YOGA, Intensidad = NivelIntensidad.BAJA, DuracionMinutos = 60, Descripcion = "Respiración & equilibrio <básico>" },
            new Actividad { Nombre = "Zumba", Tipo = TipoActividad.ZUMBA, Intensidad = NivelIntensidad.MEDIA, DuracionMinutos = 50, Activa = false });
        _context.SaveChanges();

        var lote = _servicio.ExportarActividades(_carpeta, idUsuario: 1);

        Assert.Empty(EsquemaIntercambio.Errores(XDocument.Load(RutaCompleta(lote))));
        Assert.Equal(2, lote.NumRegistros);
    }

    [Fact]
    public void ExportarClientes_DejaFueraLosQueNoCumplenElEsquemaYExportaElResto()
    {
        // La web admite estos datos (solo pide que no estén vacíos), pero no son válidos para el intercambio
        AnyadirClientes(Cliente("11111111H", "angels@gentefit.test"),
                        Cliente("1234", "dni.corto@gentefit.test"),
                        Cliente("22222222J", "telefono@gentefit.test", "llamar tarde"));

        var lote = _servicio.ExportarClientes(_carpeta, idUsuario: 1);

        var documento = XDocument.Load(RutaCompleta(lote));
        Assert.Empty(EsquemaIntercambio.Errores(documento));
        Assert.Equal(1, lote.NumRegistros);
        Assert.Equal("1", (string?)documento.Root!.Attribute("total"));
        Assert.Equal("11111111H", (string?)documento.Root.Element("cliente")!.Attribute("dni"));

        Assert.Equal(2, _servicio.Descartados.Count);
        Assert.Contains(_servicio.Descartados, d => d.Contains("cliente 1234") && d.Contains("dni"));
        Assert.Contains(_servicio.Descartados, d => d.Contains("cliente 22222222J") && d.Contains("telefono"));
        Assert.Single(_context.Lotes);
    }

    [Fact]
    public void ExportarDosVeces_VuelveAEmpezarLaListaDeDescartados()
    {
        AnyadirClientes(Cliente("1234", "dni.corto@gentefit.test"));
        _servicio.ExportarClientes(_carpeta, idUsuario: 1);
        Assert.Single(_servicio.Descartados);

        _context.Actividades.Add(new Actividad { Nombre = "Core", Tipo = TipoActividad.CORE, Intensidad = NivelIntensidad.MEDIA, DuracionMinutos = 30 });
        _context.SaveChanges();
        _servicio.ExportarActividades(_carpeta, idUsuario: 1);

        Assert.Empty(_servicio.Descartados);
    }

    // ------------------------------------------------------------ ficheros que llegan de Odoo

    [Fact]
    public void Esquema_AceptaElFicheroQueGeneraOdoo()
    {
        // Mismo formato que escribe odoo/odoo_a_app.py: origen="odoo", sin lote ni fechas
        var documento = XDocument.Parse("""
            <?xml version="1.0" encoding="utf-8"?>
            <clientes exportado="2026-12-02T19:30:00" origen="odoo" total="2">
              <cliente dni="44444444A">
                <nombre>Pau</nombre>
                <apellidos>Serra Mas</apellidos>
                <email>pau@gentefit.test</email>
                <telefono>611 444 444</telefono>
              </cliente>
              <cliente dni="Y7654321G">
                <nombre>Joan</nombre>
                <apellidos>Vidal</apellidos>
                <email>joan@gentefit.test</email>
              </cliente>
            </clientes>
            """);

        Assert.Empty(EsquemaIntercambio.Errores(documento));
    }

    [Fact]
    public void Esquema_EnElFicheroDePruebaDeLaCarpetaOdooSoloFallaElClienteSinCorreo()
    {
        // odoo/pruebas/clientes_exportados_app.xml trae a propósito un cliente sin email (55555555K)
        // para probar que app_a_odoo.py lo descarta. El esquema tiene que señalar ese y ninguno más.
        string ruta = Path.Combine(RaizRepositorio(), "odoo", "pruebas", "clientes_exportados_app.xml");

        var errores = EsquemaIntercambio.ErroresFichero(ruta);

        var registro = Assert.Single(errores.Select(e => e.Registro).Distinct());
        Assert.Equal("55555555K", (string?)registro!.Attribute("dni"));
        Assert.Contains("email", errores[0].Mensaje);
    }

    // Cada caso es un fichero que no cumple una regla distinta del esquema
    public static TheoryData<string, string> FicherosNoValidos => new()
    {
        { "sin email",
          "<clientes exportado='2026-12-02T19:30:00' total='1'><cliente dni='11111111H'><nombre>A</nombre><apellidos>B</apellidos></cliente></clientes>" },
        { "DNI con formato incorrecto",
          "<clientes exportado='2026-12-02T19:30:00' total='1'><cliente dni='111H'><nombre>A</nombre><apellidos>B</apellidos><email>a@b.es</email></cliente></clientes>" },
        { "DNI repetido",
          "<clientes exportado='2026-12-02T19:30:00' total='2'><cliente dni='11111111H'><nombre>A</nombre><apellidos>B</apellidos><email>a@b.es</email></cliente><cliente dni='11111111H'><nombre>C</nombre><apellidos>D</apellidos><email>c@d.es</email></cliente></clientes>" },
        { "nombre vacío",
          "<clientes exportado='2026-12-02T19:30:00' total='1'><cliente dni='11111111H'><nombre>  </nombre><apellidos>B</apellidos><email>a@b.es</email></cliente></clientes>" },
        { "campos en otro orden",
          "<clientes exportado='2026-12-02T19:30:00' total='1'><cliente dni='11111111H'><email>a@b.es</email><nombre>A</nombre><apellidos>B</apellidos></cliente></clientes>" },
        { "sin fecha de exportación",
          "<clientes total='0'/>" },
        { "código de lote de otro tipo",
          "<clientes lote='ACT-20261202-190000' exportado='2026-12-02T19:30:00' total='0'/>" },
        { "tipo de actividad desconocido",
          "<actividades exportado='2026-12-02T19:30:00' total='1'><actividad codigo='GF-ACT-0001'><nombre>Pilates</nombre><tipo>PILATES</tipo><intensidad>BAJA</intensidad><duracionMinutos>50</duracionMinutos></actividad></actividades>" },
        { "duración cero",
          "<actividades exportado='2026-12-02T19:30:00' total='1'><actividad codigo='GF-ACT-0001'><nombre>Yoga</nombre><tipo>YOGA</tipo><intensidad>BAJA</intensidad><duracionMinutos>0</duracionMinutos></actividad></actividades>" },
        { "raíz desconocida",
          "<reservas exportado='2026-12-02T19:30:00' total='0'/>" },
    };

    [Theory]
    [MemberData(nameof(FicherosNoValidos))]
    public void Esquema_RechazaLosFicherosQueNoCumplenLasReglas(string caso, string xml)
    {
        var errores = EsquemaIntercambio.Errores(XDocument.Parse(xml, LoadOptions.SetLineInfo));

        Assert.True(errores.Count > 0, $"El esquema debería rechazar el caso «{caso}»");
    }

    [Fact]
    public void Validar_LanzaX06ConElMotivo()
    {
        var documento = XDocument.Parse(
            "<clientes exportado='2026-12-02T19:30:00' total='1'><cliente dni='111H'><nombre>A</nombre><apellidos>B</apellidos><email>a@b.es</email></cliente></clientes>");

        var ex = Assert.Throws<GenteFitException>(() => EsquemaIntercambio.Validar(documento, "prueba.xml"));

        Assert.Equal("X-06", ex.Codigo);
        Assert.Contains("prueba.xml", ex.Message);
        Assert.Contains("111H", ex.Message);
    }

    [Fact]
    public void ErroresFichero_RechazaFicherosMalFormadosConDtdOInexistentes()
    {
        Directory.CreateDirectory(_carpeta);
        string malFormado = Path.Combine(_carpeta, "mal.xml");
        string xxe = Path.Combine(_carpeta, "xxe.xml");
        File.WriteAllText(malFormado, "<clientes><cliente>");
        File.WriteAllText(xxe, "<?xml version='1.0'?><!DOCTYPE clientes [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><clientes>&x;</clientes>");

        Assert.NotEmpty(EsquemaIntercambio.ErroresFichero(malFormado));
        Assert.NotEmpty(EsquemaIntercambio.ErroresFichero(xxe));
        Assert.NotEmpty(EsquemaIntercambio.ErroresFichero(Path.Combine(_carpeta, "no-existe.xml")));
    }

    // Sube desde bin/Debug/net10.0 hasta la carpeta que contiene xml/esquema (la raíz del repositorio)
    private static string RaizRepositorio()
    {
        var carpeta = new DirectoryInfo(AppContext.BaseDirectory);
        while (carpeta != null && !Directory.Exists(Path.Combine(carpeta.FullName, "xml", "esquema")))
            carpeta = carpeta.Parent;
        return carpeta?.FullName ?? throw new DirectoryNotFoundException("No se encuentra la raíz del repositorio.");
    }
}
