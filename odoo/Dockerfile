# Imagen de Odoo 18 para GenteFit (Producto 5).
# Solo añade unidecode, que necesitan los módulos OCA de la AEAT (l10n_es_aeat).
FROM odoo:18
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-unidecode \
 && rm -rf /var/lib/apt/lists/*
USER odoo
