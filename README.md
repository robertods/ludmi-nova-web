# Ludmi Nova · Archivo musical

Sitio estático para GitHub Pages. El repositorio incluye el HTML generado, de modo que el alojamiento solo sirve archivos. La generación requiere Python 3.12 y el navegador usa HTML, CSS y JavaScript nativos.

## Estructura y edición

- `data/catalog.json` es la fuente del contenido público. Contiene la identidad visual y editorial, las taxonomías, las canciones, los lanzamientos y las selecciones temáticas.
- `scripts/build.py` valida el catálogo y genera `index.html`, `letras.html`, `pages/`, `404.html`, `sitemap.xml` y `robots.txt`.
- `style.css`, `app.js` e `images/` contienen los estilos, el buscador y las imágenes públicas optimizadas. Las etiquetas de distribución se enlazan directamente a plataformas musicales.
- `CNAME` conserva la configuración del dominio. Las imágenes originales y el documento de letras anteriores se conservan como referencia histórica. El generador usa exclusivamente `data/catalog.json`.

### Canciones y lanzamientos

1. Agregá una entrada en `songs` con un `id` permanente en minúsculas, `title` y `languages`. Agregá las estrofas a `stanzas` y usá saltos de línea dentro de cada estrofa.
2. Si están confirmados, cargá `description`, `inspiration`, `genres`, `subgenres`, `themes`, `moods`, `date` (AAAA-MM-DD), `duration` (segundos), `cover`, `fullCover` (portada en resolución original), `isrc` y `platforms` (nombre y URL HTTPS). Las clasificaciones deben pertenecer a la taxonomía.
3. Para reproducir audio local, agregá a `audio` la ruta absoluta dentro del sitio de un archivo autorizado. Se publicará con controles nativos y `preload="none"`. La reproducción termina al navegar a otra página.
4. Agregá los lanzamientos en `releases` con `id`, `title`, `type` (Álbum, EP, Single o Playlist), `cover` y `tracks` en el orden de publicación. Cada pista referencia el identificador de la canción. Podés completar `description`, `date`, `genres`, `upc` y `platforms`. Usá `fullCover` para indicar una portada en resolución original. Si los enlaces de escucha están pendientes, usá `"listeningSoon": true` y retirá ese campo cuando agregues las plataformas. Una canción puede figurar en varios lanzamientos y conserva una sola URL.
5. Ejecutá el generador y revisá los cambios. Conservá los identificadores publicados. Si una URL publicada debe cambiar, configurá un 301 hacia su equivalente en la capa de alojamiento y comprobá la respuesta HTTP tras desplegar.

### Selecciones temáticas

Agregá una entrada en `categories` con `id`, `title`, una introducción específica en `description` y un `selector` de etiquetas del catálogo. Cada criterio debe coincidir y la selección necesita al menos tres canciones. Antes de publicar revisá que el conjunto sea coherente, que la introducción explique su relación y que la página aporte una lectura distinta de las existentes. Los filtros de la página Letras operan en el navegador y los enlaces a filtros usan fragmentos, de modo que el sitemap solo contiene páginas editoriales seleccionadas.

## Generación y despliegue

```sh
python3 scripts/build.py
python3 scripts/build.py --check
node --check app.js
python3 -m http.server 8000
```

Abrí `http://localhost:8000/` para probar la copia local. Incluí en el commit los datos, recursos y archivos generados. Publicá desde la raíz de la rama configurada en GitHub Pages y conservá el dominio personalizado. Verificá HTTPS, el sitemap y una URL inexistente, que debe responder HTTP 404 y mostrar `404.html`. El servidor de desarrollo de Python devuelve su propia respuesta de error para rutas inexistentes.

Para reutilizar la solución en Feedbad, partí de una copia independiente. Reemplazá `artist`, catálogo, recursos e identidad visual, y actualizá `CNAME`. Revisá los textos editoriales de portada en `build_home`. Usá un despliegue por dominio.

## Auditoría y estrategia SEO

El dominio actual respondió HTTP 200 desde GitHub Pages. En la versión anterior del repositorio, la portada era una landing promocional y las letras solo aparecían tras la ejecución de JavaScript. Los cambios de canción se reflejaban en fragmentos de una sola URL. Faltaban canónicas, sitemap, robots y datos estructurados en el repositorio. Las portadas originales sumaban unos 41 MB y las que usa la versión nueva suman aproximadamente 1,1 MB.

La implementación genera HTML estático completo con enlaces rastreables, títulos y descripciones, canónicas, vistas previas, rutas de navegación y un sitemap. Conserva la portada y `/letras.html`, incluidos los fragmentos históricos que llevan al ítem correspondiente en la página Letras. Conserva `#musica` como punto de entrada desde enlaces previos. GitHub Pages controla los códigos HTTP y las cabeceras de caché. Se mantiene la configuración actual de alojamiento.

Los datos JSON-LD relacionan el sitio, la artista, las grabaciones y los lanzamientos mediante identificadores estables. La biografía queda fuera de la entidad musical. El generador puede incorporar ediciones con UPC en `MusicRelease`. Se pospone `llms.txt` hasta que haya un caso concreto de uso y se mantiene accesible el HTML público. [MusicAlbum](https://schema.org/MusicAlbum) · [MusicRecording](https://schema.org/MusicRecording) · [MusicRelease](https://schema.org/MusicRelease)

### Después de desplegar

- En Google Search Console agregá la propiedad de dominio, copiá el registro TXT indicado al DNS y verificá la propiedad. En Sitemaps enviá `https://ludminova.com/sitemap.xml`. Usá Inspección de URLs y el informe de indexación para revisar la portada, un lanzamiento y una canción, comprobar la canónica seleccionada y detectar problemas de rastreo. [Inspección de URLs](https://support.google.com/webmasters/answer/12482179)
- En Bing Webmaster Tools importá la propiedad verificada o agregala y verificá el dominio. Enviá el sitemap y revisá Inspección de URL y Site Explorer para detectar problemas de rastreo e indexación. [Verificación](https://www.bing.com/webmasters/help/add-and-verify-site-12184f8b) · [Inspección](https://www.bing.com/webmasters/help/url-inspection-55a30305)
- Probá una página de canción y una de lanzamiento en el validador de Schema.org. Medí la versión publicada en Lighthouse y revisá Core Web Vitals cuando haya datos de campo. [Validador de Schema.org](https://validator.schema.org/)

## Contenido pendiente

- Audio autorizado, fechas, duraciones, géneros por obra, enlaces musicales directos e identificadores ISRC y UPC.
- Descripciones y contexto creativo restantes. Las primeras clasificaciones de temática y ánimo se basan en una lectura editorial de las letras.
- Texto del creador sobre el origen, producción, uso de IA, evolución y filosofía.
