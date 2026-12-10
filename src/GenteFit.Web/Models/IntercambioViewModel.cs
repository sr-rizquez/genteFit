using System.ComponentModel.DataAnnotations;
using GenteFit.Datos;

namespace GenteFit.Web.Models;

// Pantalla "Intercambio Odoo" (Producto 4): parámetros del lote que se exporta y últimos lotes
public class IntercambioViewModel
{
    [Display(Name = "Qué se exporta")]
    public TipoLote Tipo { get; set; } = TipoLote.CLIENTES;

    [Display(Name = "Carpeta de salida")]
    [Required(ErrorMessage = "Indica la carpeta donde se guarda el fichero.")]
    [StringLength(200, ErrorMessage = "La ruta de la carpeta es demasiado larga.")]
    public string Carpeta { get; set; } = "";

    public List<LoteIntercambio> Lotes { get; set; } = [];
}

// Pantalla "Parámetros de conexión con Odoo" (Producto 4): se guardan en odoo/.env
public class ParametrosOdooViewModel
{
    [Display(Name = "Dirección de Odoo")]
    [Required(ErrorMessage = "Indica la dirección de Odoo, por ejemplo http://localhost:8069.")]
    [Url(ErrorMessage = "La dirección tiene que empezar por http:// o https://.")]
    [StringLength(200, ErrorMessage = "La dirección es demasiado larga.")]
    public string Url { get; set; } = "";

    [Display(Name = "Base de datos")]
    [Required(ErrorMessage = "Indica la base de datos de Odoo.")]
    [StringLength(100, ErrorMessage = "El nombre de la base de datos es demasiado largo.")]
    public string BaseDatos { get; set; } = "";

    [Display(Name = "Usuario")]
    [Required(ErrorMessage = "Indica el usuario de Odoo.")]
    [StringLength(100, ErrorMessage = "El usuario es demasiado largo.")]
    public string Usuario { get; set; } = "";

    // Solo se rellena para cambiarla: la clave guardada nunca se envía al navegador
    [Display(Name = "Clave API nueva")]
    [DataType(DataType.Password)]
    [StringLength(200, ErrorMessage = "La clave es demasiado larga.")]
    public string? ClaveNueva { get; set; }

    public bool HayClave { get; set; }
}
