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
