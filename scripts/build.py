#!/usr/bin/env python3
"""Generate the permanent, static music archive from one catalog."""
import argparse
from datetime import date
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/catalog.json").read_text())
ARTIST = DATA["artist"]
NAME = ARTIST["name"]
ORIGIN = ARTIST["origin"]
TAXONOMY = DATA["taxonomy"]
FIELDS = {
    "genres": "Género", "subgenres": "Subgénero", "themes": "Temática",
    "moods": "Estado de ánimo", "languages": "Idioma", "releases": "Lanzamiento",
}
RELEASE_TYPES = {"Álbum": "AlbumRelease", "EP": "EPRelease", "Single": "SingleRelease"}
OFFICIAL = "/pages/informacion-oficial/"
EXPLORE = "/pages/explorar/"
DISCOGRAPHY = "/pages/discografia/"
LYRICS = "/letras.html"
BIO = "/pages/biografia/"
NAV = {"/": "Inicio", DISCOGRAPHY: "Discografía", LYRICS: "Letras",
       EXPLORE: "Explorar", BIO: "Ludmi"}
PAGES = {}
ASSET_VERSION = {name: sha256((ROOT / name).read_bytes()).hexdigest()[:12]
                 for name in ("app.js", "style.css")}


def index(records):
    result = {}
    for record in records:
        slug = record["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in result:
            raise ValueError(f"Identificador inválido o repetido: {slug}")
        if not record["title"].strip():
            raise ValueError(f"Falta el título de {slug}")
        result[slug] = record
    return result


SONGS = index(DATA["songs"])
RELEASES = index(DATA["releases"])
CATEGORIES = index(DATA["categories"])


def track_url(song):
    return f'/pages/canciones/{song["id"]}/'


def release_url(release):
    return f'{DISCOGRAPHY}{release["id"]}/'


def category_url(category):
    return f'{EXPLORE}{category["id"]}/'


def absolute(path):
    return ORIGIN + path


def entity(path, fragment):
    return {"@id": f'{absolute(path)}#{fragment}'}


def memberships(song):
    return [release for release in RELEASES.values() if song["id"] in release["tracks"]]


def matches(category, song):
    return all(value in song.get(field, []) for field, value in category["selector"].items())


def resource(path):
    if not path.startswith("/") or ".." in Path(path).parts or not (ROOT / path[1:]).is_file():
        raise ValueError(f"Recurso local inválido o faltante: {path}")


def validate():
    if not NAME.strip() or not ARTIST["description"].strip() or not ARTIST["tagline"].strip():
        raise ValueError("Faltan datos obligatorios de la artista")
    if urlsplit(ORIGIN).scheme != "https" or ORIGIN != f"https://{urlsplit(ORIGIN).netloc}":
        raise ValueError("El origen debe ser un dominio HTTPS sin ruta")
    for key in ("portrait", "avatar", "logo"):
        resource(ARTIST[key])
    if ARTIST.get("bioPortrait"):
        resource(ARTIST["bioPortrait"])
    for label, url in ARTIST.get("socialLinks", {}).items():
        resource(f"/images/social/{label.lower()}.svg")
        if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
            raise ValueError(f"Enlace de red social inválido: {url}")
    fragments = set()
    for record in [ARTIST, *SONGS.values(), *RELEASES.values()]:
        for key in ("cover", "fullCover", "audio"):
            if key in record:
                resource(record[key])
        for url in record.get("platforms", {}).values():
            if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
                raise ValueError(f"Enlace de plataforma inválido: {url}")
        for field in TAXONOMY.keys() & record.keys():
            values = record[field]
            if not isinstance(values, list) or len(values) != len(set(values)) or set(values) - set(TAXONOMY[field]):
                raise ValueError(f"Taxonomía inválida: {record.get('title', NAME)} / {field}")
        if "date" in record and date.fromisoformat(record["date"]).isoformat() != record["date"]:
            raise ValueError(f"Fecha inválida: {record['date']}")
    for song in SONGS.values():
        if not song.get("languages") or not (song.get("stanzas") or song.get("description") or song.get("audio")):
            raise ValueError(f"Canción sin idioma o contenido: {song['id']}")
        if "duration" in song and (type(song["duration"]) is not int or song["duration"] <= 0):
            raise ValueError(f"Duración inválida: {song['id']}")
        fragment = song.get("legacyFragment")
        if fragment:
            if fragment in fragments:
                raise ValueError(f"Fragmento anterior duplicado: {fragment}")
            fragments.add(fragment)
    for release in RELEASES.values():
        tracks = release["tracks"]
        if (release["type"] not in {*RELEASE_TYPES, "Playlist"} or not tracks or
                len(set(tracks)) != len(tracks) or set(tracks) - SONGS.keys()):
            raise ValueError(f"Lanzamiento inválido: {release['id']}")
        if release.get("listeningSoon") and release.get("platforms"):
            raise ValueError(f"El lanzamiento ya tiene enlaces de escucha: {release['id']}")
        resource(release["cover"])
    for category in CATEGORIES.values():
        selector = category["selector"]
        if not category["description"].strip() or not selector or any(
            field not in TAXONOMY or value not in TAXONOMY[field] for field, value in selector.items()
        ) or sum(matches(category, song) for song in SONGS.values()) < 3:
            raise ValueError(f"Categoría sin selección suficiente: {category['id']}")


def link(path, label, attributes=""):
    return f'<a href="{escape(path)}"{attributes}>{escape(label)}</a>'


def image(path, alt, css="", eager=False):
    loading = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return f'<img src="{escape(path)}" alt="{escape(alt)}" class="{css}" {loading} decoding="async">'


def platforms(record):
    return "".join(link(url, label, ' target="_blank" rel="noopener"')
                   for label, url in record.get("platforms", {}).items())


def definition_list(items):
    rows = "".join(f'<div><dt>{escape(key)}</dt><dd>{value}</dd></div>' for key, value in items if value)
    return f'<dl class="facts">{rows}</dl>' if rows else ""


def paragraphs(lines, *, emphasis=False):
    escaped = (escape(line) for line in lines)
    if emphasis:
        escaped = (re.sub(r"\*([^*]+)\*", r"<em>\1</em>", line) for line in escaped)
    return "".join(f'<p>{line}</p>' for line in escaped)


def intro(title, description, eyebrow=""):
    label = f'<p class="eyebrow">{escape(eyebrow)}</p>' if eyebrow else ""
    return f'<header class="intro">{label}<h1>{escape(title)}</h1><p>{escape(description)}</p></header>'


def list_links(records, url, ordered=False):
    tag = "ol" if ordered else "ul"
    items = "".join(f'<li>{link(url(record), record["title"])}</li>' for record in records)
    return f'<{tag} class="links-list">{items}</{tag}>' if items else ""


def artist_schema():
    return {
        "@type": "MusicGroup", **entity(OFFICIAL, "artista"), "name": NAME,
        "url": absolute(OFFICIAL), "description": ARTIST["description"],
        "image": absolute(ARTIST["portrait"]), "genre": ARTIST.get("genres"),
        "sameAs": list(ARTIST.get("platforms", {}).values()),
    }


def page(path, title, description, content, active=None, crumbs=(), nodes=(),
         page_type="WebPage", share_image=None, share_image_alt=None, indexable=True):
    canonical = absolute(path)
    full_title = f"{title} | {NAME}"
    current_path = active or path
    nav = "".join(link(url, label, ' aria-current="page"' if url == current_path and url == path
                       else ' aria-current="location"' if url == current_path else "")
                  for url, label in NAV.items())
    cover = absolute(share_image or ARTIST["portrait"])
    breadcrumb = ""
    graph = []
    if crumbs:
        trail = [("/", "Inicio"), *crumbs, (path, title)]
        breadcrumb = '<nav class="breadcrumbs" aria-label="Ruta de navegación"><ol>' + "".join(
            f'<li>{link(url, label) if url != path else escape(label)}</li>' for url, label in trail
        ) + '</ol></nav>'
        graph.append({
            "@type": "BreadcrumbList", **entity(path, "ruta"),
            "itemListElement": [{"@type": "ListItem", "position": position,
                                 "name": label, "item": absolute(url)}
                                for position, (url, label) in enumerate(trail, 1)],
        })
    website = {"@type": "WebSite", **entity("/", "sitio"), "url": ORIGIN + "/",
               "name": NAME, "inLanguage": ARTIST["language"]}
    page_node = {"@type": page_type, **entity(path, "pagina"), "url": canonical,
                 "name": title, "description": description, "inLanguage": ARTIST["language"],
                 "isPartOf": entity("/", "sitio"), "about": entity(OFFICIAL, "artista")}
    if nodes:
        page_node["mainEntity"] = {"@id": nodes[0]["@id"]}
    if crumbs:
        page_node["breadcrumb"] = entity(path, "ruta")
    schema = json.dumps({"@context": "https://schema.org",
                         "@graph": [website, page_node, artist_schema(), *graph, *nodes]},
                        ensure_ascii=False).replace("<", "\\u003c")
    seo = (f'<link rel="canonical" href="{escape(canonical)}">\n'
           f'<script type="application/ld+json">{schema}</script>' if indexable else
           '<meta name="robots" content="noindex">')
    metadata = {
        "og:type": "website", "og:site_name": NAME, "og:title": full_title,
        "og:description": description, "og:image": cover, "og:url": canonical,
    }
    if share_image_alt:
        metadata["og:image:alt"] = share_image_alt
        metadata["twitter:image:alt"] = share_image_alt
    social = "\n".join(f'<meta property="{key}" content="{escape(value)}">' for key, value in metadata.items())
    PAGES[path] = (indexable, f"""<!doctype html>
<!-- Generado por scripts/build.py -->
<html lang="{escape(ARTIST["language"])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(full_title)}</title>
<meta name="description" content="{escape(description)}">
{social}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{escape(cover)}">
{seo}
<link rel="icon" href="/images/favicon.png" type="image/png">
<link rel="stylesheet" href="/style.css?v={ASSET_VERSION["style.css"]}">
<script src="/app.js?v={ASSET_VERSION["app.js"]}" defer></script>
</head>
<body>
<a class="skip" href="#contenido">Saltar al contenido</a>
<header class="site-header">
  <div class="shell header-inner">
    <a href="/" class="brand">{image(ARTIST["avatar"], "", eager=True)}{escape(NAME)}</a>
    <nav aria-label="Navegación principal">{nav}</nav>
  </div>
</header>
<main id="contenido" class="shell" tabindex="-1">
{breadcrumb}
{content}
</main>
<footer class="site-footer">{social_links()}<div class="shell footer-inner">
  <a href="/" class="brand">{escape(NAME)}</a>
  {link(OFFICIAL, "Información oficial")}
</div></footer>
</body>
</html>
""")


def social_links():
    links = ARTIST.get("socialLinks", {})
    if not links:
        return ""
    icons = "".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener">'
        f'<img src="/images/social/{escape(label.lower())}.svg" '
        f'alt="{escape(label)}" width="24" height="24"></a>'
        for label, url in links.items()
    )
    return f'\n<nav class="shell footer-social" aria-label="Redes sociales">{icons}</nav>\n'


def listening_status(release):
    return '<p class="listening-status">Escucha próximamente</p>' if release.get("listeningSoon") else ""


def cards(releases, heading="h3"):
    return '<div class="cards">' + "".join(
        release_card(release, heading) for release in releases
    ) + '</div>'


def release_card(release, heading):
    title = release["title"]
    listening_links = []
    for label, url in release.get("platforms", {}).items():
        if label in {"Spotify", "YouTube", "YouTube Music"}:
            listening_links.append(platform_button(label, url, title))
    listening = (
        f'<div class="release-platforms compact-platforms">{"".join(listening_links)}</div>'
        if listening_links else ""
    )
    return (
        f'<article class="card"><a href="{release_url(release)}">'
        f'{image(release["cover"], f"Portada de {title}")}'
        f'<div><p class="eyebrow">{escape(release["type"])}</p>'
        f'<{heading}>{escape(title)}</{heading}>{listening_status(release)}</div></a>'
        f'{listening}</article>'
    )


def release_carousel():
    if not RELEASES:
        return ""
    slides = "".join(release_card(release, "h3") for release in RELEASES.values())
    return f"""
<div class="release-carousel" data-release-carousel>
  <div class="release-track" id="portadas" role="group" aria-label="Portadas de lanzamientos" tabindex="0">
    {slides}
  </div>
  <div class="release-controls" hidden>
    <button type="button" class="button outline" data-prev aria-controls="portadas">Anterior</button>
    <button type="button" class="button outline" data-next aria-controls="portadas">Siguiente</button>
  </div>
</div>"""


def platform_button(label, url, release_title=None):
    icons = {
        "Spotify": "spotify", "Apple Music": "apple-music",
        "YouTube Music": "youtube-music", "YouTube": "youtube-music",
    }
    icon = icons.get(label)
    if icon:
        artwork = f'<img src="/images/platforms/{icon}.png" alt="" width="24" height="24">'
    else:
        artwork = (
            '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'aria-hidden="true" focusable="false"><path d="M11 18V5l8-2v13"/>'
            '<ellipse cx="8" cy="18" rx="3" ry="2"/>'
            '<ellipse cx="16" cy="16" rx="3" ry="2"/></svg>'
        )
    name = f' aria-label="{escape(f"Escuchar {release_title} en {label}")}"' if release_title else ""
    return (
        f'<a class="button light platform-button" href="{escape(url)}" target="_blank" rel="noopener"{name}>'
        f'{artwork}{escape(label)}</a>'
    )


def detail_platforms(record):
    buttons = "".join(platform_button(label, url, record["title"])
                      for label, url in record.get("platforms", {}).items())
    return f'<div class="actions platform-links compact-platforms">{buttons}</div>' if buttons else ""


def hero_platforms():
    return "".join(platform_button(label, url) for label, url in ARTIST.get("platforms", {}).items())


def build_home():
    page("/", "Home", ARTIST["description"], f"""
<section class="hero" id="inicio">
  {image(ARTIST["portrait"], f"Retrato de {NAME}", "hero-portrait", True)}
  <div class="hero-copy">
    <img src="{escape(ARTIST["logo"])}" width="714" height="435" class="hero-logo" alt="{escape(NAME)}">
    <h1>{escape(ARTIST["tagline"])}</h1>
    <p>Artista de música pop.</p>
    <div class="actions hero-platforms" id="contacto" role="group" aria-label="Escuchar en plataformas">{hero_platforms()}</div>
  </div>
</section>
<section class="section" id="musica">
  <div class="section-heading"><h2>Discografía</h2>{link(DISCOGRAPHY, "Todos los lanzamientos")}</div>
{release_carousel()}
</section>
<section class="section discovery">
  <div><h2>Explorar música</h2><p>Encuentra canciones por temática, estado de ánimo, género o idioma.</p></div>
  <div class="actions">{link(EXPLORE, "Explorar el catálogo", ' class="button primary"')}</div>
</section>
""")


def filter_options(field):
    if field == "releases":
        return [(release["id"], release["title"]) for release in RELEASES.values()]
    values = sorted({value for song in SONGS.values() for value in song.get(field, [])})
    return [(value, TAXONOMY[field][value] if field == "languages" else value) for value in values]


def build_lyrics():
    filters = []
    for field, label in FIELDS.items():
        options = filter_options(field)
        if options:
            items = "".join(f'<option value="{escape(value)}">{escape(name)}</option>' for value, name in options)
            filters.append(f'<label>{label}<select name="{field}"><option value="">Todas las opciones</option>{items}</select></label>')
    rows = []
    for song in sorted(SONGS.values(), key=lambda record: record["title"].casefold()):
        releases = memberships(song)
        tags = {field: song.get(field, []) for field in TAXONOMY}
        tags["releases"] = [release["id"] for release in releases]
        tags = escape(json.dumps(tags, ensure_ascii=False))
        context = " · ".join(release["title"] for release in releases)
        summary = f'<span>{escape(context)}</span>' if context else ""
        anchor = f' id="{escape(song["legacyFragment"])}"' if song.get("legacyFragment") else ""
        rows.append(f'<li{anchor} data-song="{tags}">{link(track_url(song), song["title"])}{summary}</li>')
    description = f"Busca las canciones de {NAME} por título, lanzamiento, temática, estado de ánimo e idioma."
    page(LYRICS, "Letras", description, intro("Letras", description, NAME) + f"""
<form class="filter-panel" data-filters hidden>
  <label class="search-field">Título<input name="title" type="search" placeholder="Buscar una canción" autocomplete="off"></label>
  {"".join(filters)}
  <button class="button outline" type="button" data-clear-filters>Limpiar filtros</button>
</form>
<p class="results" id="resultados" role="status" hidden></p>
<ul class="song-directory">{"".join(rows)}</ul>""")


def optional_metadata(record):
    dates = []
    if "date" in record:
        day = date.fromisoformat(record["date"])
        dates.append(("Publicación", f'<time datetime="{day}">{day:%d/%m/%Y}</time>'))
    return dates


def metadata_schema(record):
    keys = {"description": "description", "genres": "genre", "languages": "inLanguage",
            "date": "datePublished", "isrc": "isrcCode"}
    fields = {schema_key: record[key] for key, schema_key in keys.items() if record.get(key)}
    if record.get("platforms"):
        fields["sameAs"] = list(record["platforms"].values())
    if record.get("cover"):
        fields["image"] = absolute(record["cover"])
    return fields


def detail_heading(heading, cover, cover_title, full_cover=None):
    if not cover:
        return f'<div class="detail-head">{heading}</div>'
    label = f"Portada de {cover_title}"
    thumbnail = image(cover, label, "detail-cover", True)
    return f"""
<div class="detail-head">
  <a class="cover-trigger" data-cover-trigger href="{escape(full_cover or cover)}"
     aria-label="{escape(f"Ampliar portada de {cover_title}")}">{thumbnail}</a>
  {heading}
</div>
<dialog class="cover-dialog" aria-label="{escape(label)}">
  <form method="dialog"><button class="button outline" autofocus>Cerrar</button></form>
  <img alt="{escape(label)}">
</dialog>"""


def build_song(song):
    title = song["title"]
    path = track_url(song)
    releases = memberships(song)
    subtitle = f'{title}, canción de {NAME}.'
    fallback = f'Letra de «{title}», de {NAME}.' if song.get("stanzas") else subtitle
    description = song.get("description") or fallback
    categories = [category for category in CATEGORIES.values() if matches(category, song)]
    info = [(label, escape(" · ".join(
        TAXONOMY[field][value] if field == "languages" else value
        for value in song.get(field, [])
    ))) for field, label in FIELDS.items() if field != "releases"]
    info.extend(optional_metadata(song))
    if song.get("isrc"):
        info.append(("ISRC", escape(song["isrc"])))
    duration = song.get("duration")
    if duration:
        minutes, seconds = divmod(duration, 60)
        info.append(("Duración", f"{minutes}:{seconds:02d}"))
    cover = song.get("cover")
    cover_title = title
    if not cover and releases:
        cover = releases[0]["cover"]
        cover_title = releases[0]["title"]
    full_cover = song.get("fullCover") or next(
        (release["fullCover"] for release in releases
         if release["cover"] == cover and release.get("fullCover")), None
    )
    heading = intro(title, song.get("description", subtitle), NAME)
    content = detail_heading(heading, cover, cover_title, full_cover)
    content += """
<div class="actions" data-song-share hidden>
  <button type="button" class="button outline">
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
      <path d="m8.7 10.5 6.6-4m-6.6 7 6.6 4"/>
      <circle cx="6" cy="12" r="3"/>
      <circle cx="18" cy="5" r="3"/>
      <circle cx="18" cy="19" r="3"/>
    </svg>
    Compartir
  </button>
  <span role="status"></span>
</div>"""
    content += definition_list(info)
    if song.get("audio"):
        content += (f'<section class="detail-block"><h2>Escuchar</h2>'
                    f'<audio controls preload="none" src="{escape(song["audio"])}">'
                    f'{link(song["audio"], "Abrir archivo de audio")}</audio></section>')
    content += detail_platforms(song)
    if song.get("inspiration"):
        content += f'<section class="detail-block"><h2>Sobre la canción</h2>{paragraphs([song["inspiration"]])}</section>'
    if song.get("stanzas"):
        content += f'<section class="detail-block lyrics"><h2>Letra</h2>{paragraphs(song["stanzas"])}</section>'
    if releases:
        items = "".join(
            f'<li>{link(release_url(release), release["title"])}{detail_platforms(release)}</li>'
            for release in releases
        )
        content += f'<section class="detail-block"><h2>Lanzamientos</h2><ul class="links-list">{items}</ul></section>'
    if categories:
        related = {other["id"]: other for category in categories for other in SONGS.values()
                   if other["id"] != song["id"] and matches(category, other)}
        content += f'<section class="detail-block"><h2>Explorar por temática</h2>{list_links(categories, category_url)}</section>'
        content += f'<section class="detail-block"><h2>Canciones relacionadas</h2>{list_links(related.values(), track_url)}</section>'
    recording = {"@type": "MusicRecording", **entity(path, "grabacion"), "name": title,
                 "url": absolute(path), "byArtist": entity(OFFICIAL, "artista"), **metadata_schema(song)}
    for release in releases:
        field = "inPlaylist" if release["type"] == "Playlist" else "inAlbum"
        recording.setdefault(field, []).append(entity(release_url(release), "lanzamiento"))
    if duration:
        recording["duration"] = f"PT{duration}S"
    share_release = next((release for release in releases if release["type"] == "Álbum"),
                         releases[0] if releases else None)
    share_cover = share_release["cover"] if share_release else cover
    share_alt = (f'Portada de {share_release["title"]}' if share_release else
                 f"Portada de {cover_title}" if cover else f"Retrato de {NAME}")
    page(path, title, description, content, LYRICS, [(LYRICS, "Letras")], [recording],
         share_image=share_cover, share_image_alt=share_alt)


def build_release(release):
    title = release["title"]
    path = release_url(release)
    tracks = [SONGS[track] for track in release["tracks"]]
    description = release.get("description") or f'«{title}» de {NAME}. Consulta el listado de canciones y sus letras.'
    heading = intro(title, release.get("description", NAME), release["type"])
    content = detail_heading(heading, release["cover"], title, release.get("fullCover"))
    info = optional_metadata(release) + [("Género", escape(" · ".join(release.get("genres", [])))),
                                         ("UPC", escape(release.get("upc", "")))]
    content += definition_list(info)
    content += listening_status(release)
    content += detail_platforms(release)
    if release["id"] == "llega-navidad":
        track_cards = "".join(
            f'<article class="card"><a href="{track_url(song)}">'
            f'{image(song.get("cover") or release["cover"], "")}'
            f'<div><h3>{escape(song["title"])}</h3></div></a></article>'
            for song in tracks
        )
        track_listing = f'<div class="cards playlist-tracks">{track_cards}</div>'
    else:
        track_listing = list_links(tracks, track_url, ordered=True)
    content += f'<section class="detail-block"><h2>Canciones</h2>{track_listing}</section>'
    album = {
        "@type": "MusicPlaylist" if release["type"] == "Playlist" else "MusicAlbum",
        **entity(path, "lanzamiento"), "name": title, "url": absolute(path),
        **metadata_schema(release),
        "numTracks": len(tracks), "track": {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": position, "item": entity(track_url(song), "grabacion")}
            for position, song in enumerate(tracks, 1)
        ]},
    }
    if release["type"] in RELEASE_TYPES:
        album["albumReleaseType"] = "https://schema.org/" + RELEASE_TYPES[release["type"]]
        album["byArtist"] = entity(OFFICIAL, "artista")
    nodes = [album]
    if release["type"] in RELEASE_TYPES and release.get("upc"):
        album["albumRelease"] = entity(path, "edicion")
        nodes.append({"@type": "MusicRelease", **entity(path, "edicion"), "name": title,
                      "releaseOf": entity(path, "lanzamiento"), "gtin": release["upc"]})
    page(path, title, description, content, DISCOGRAPHY, [(DISCOGRAPHY, "Discografía")],
         nodes, share_image=release["cover"])


def build_explore():
    description = f"Descubre la música de {NAME} a través de las historias y emociones de sus canciones."
    groups = []
    for field, label in FIELDS.items():
        if field == "releases":
            continue
        options = "".join(link(f"{LYRICS}#{field}={quote(value, safe="")}", name, ' class="chip"')
                          for value, name in filter_options(field))
        if not options and field == "genres":
            options = escape(" · ".join(ARTIST.get("genres", [])))
        if options:
            groups.append(f'<div><h3>{label}</h3><div class="actions">{options}</div></div>')
    content = intro("Explorar música", description, NAME)
    if CATEGORIES:
        content += '<section class="detail-block"><h2>Selecciones temáticas</h2><div class="selections">'
        for category in CATEGORIES.values():
            content += (f'<article><h3>{link(category_url(category), category["title"])}</h3>'
                        f'<p>{escape(category["description"])}</p></article>')
        content += '</div></section>'
    content += f'<section class="detail-block"><h2>Explorar las letras</h2><div class="facets">{"".join(groups)}</div></section>'
    page(EXPLORE, "Explorar música", description, content)
    for category in CATEGORIES.values():
        tracks = [song for song in SONGS.values() if matches(category, song)]
        content = intro(category["title"], category["description"], "Explorar música")
        content += f'<section class="detail-block"><h2>Canciones</h2>{list_links(tracks, track_url)}</section>'
        related = [item for item in CATEGORIES.values() if item != category
                   and any(matches(item, song) for song in tracks)]
        if related:
            content += f'<section class="detail-block"><h2>Temas relacionados</h2>{list_links(related, category_url)}</section>'
        page(category_url(category), category["title"], category["description"], content,
             EXPLORE, [(EXPLORE, "Explorar música")])


def build_about():
    bio = f'La historia de {NAME}, sus gustos y su vínculo con la música.'
    closing = escape(ARTIST.get("biographyClosing", ""))
    closing = re.sub(r"\bsupernovas\b", r"<strong>\g<0></strong>", closing)
    closing_paragraph = f'<p class="bio-closing">{closing}</p>' if closing else ""
    facts = [
        (key, escape(value) + (' <span class="bio-favorite-color" aria-hidden="true"></span>'
                               if key == "Color favorito" else ""))
        for key, value in ARTIST["facts"].items()
    ]
    page(BIO, "Biografía", bio, intro("Biografía", bio, NAME) + f"""
<div class="bio-layout">
  <div class="prose">
    {paragraphs(ARTIST["biography"], emphasis=True)}
    {closing_paragraph}
    <p>{escape(ARTIST["biographySignoff"])}</p>
    <p><strong>{escape(ARTIST["biographySignature"])}</strong></p>
  </div>
  <aside>{image(ARTIST.get("bioPortrait", ARTIST["portrait"]), f"{NAME} con un gato blanco", "bio-portrait")}{definition_list(facts)}</aside>
</div>""", page_type="AboutPage")
    languages = sorted({TAXONOMY["languages"][value] for song in SONGS.values() for value in song["languages"]})
    official = [
        ("Nombre artístico", escape(NAME)),
        ("Géneros", escape(" · ".join(ARTIST.get("genres", [])))),
        ("Idiomas de las canciones", escape(" · ".join(languages))),
    ]
    page(OFFICIAL, "Información oficial", ARTIST["description"],
         intro("Información oficial", ARTIST["description"], NAME) + definition_list(official) +
         f'<div class="actions platform-links">{platforms(ARTIST)}</div>'
         f'<p>{link(DISCOGRAPHY, "Consultar discografía")}</p><p>{link(BIO, "Leer la biografía")}</p>',
         page_type="AboutPage")


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"href", "src"} and value and value.startswith(("/", "#")):
                self.paths.add(value)
            if key == "id":
                if value in self.ids:
                    raise ValueError(f"HTML con id duplicado: {value}")
                self.ids.add(value)


def validate_links():
    documents = {}
    for path, (_, html) in PAGES.items():
        parser = References()
        parser.feed(html)
        documents[path] = parser
    for path, parser in documents.items():
        for value in parser.paths:
            target = urlsplit(value)
            resolved = target.path or path
            if resolved not in documents:
                resource(resolved)
            elif target.fragment and "=" not in target.fragment and target.fragment not in documents[resolved].ids:
                raise ValueError(f"Fragmento faltante: {path} → {value}")
    visited = set()
    remaining = ["/"]
    while remaining:
        path = remaining.pop()
        if path in visited:
            continue
        visited.add(path)
        remaining.extend(urlsplit(link).path for link in documents[path].paths
                         if urlsplit(link).path in documents)
    orphaned = {path for path, (indexable, _) in PAGES.items() if indexable} - visited
    if orphaned:
        raise ValueError(f"Páginas huérfanas: {orphaned}")


def output(check):
    files = {path.lstrip("/") + ("index.html" if path.endswith("/") else ""): html
             for path, (_, html) in PAGES.items()}
    urls = "\n".join(f'  <url><loc>{escape(absolute(path))}</loc></url>'
                     for path, (indexable, _) in PAGES.items() if indexable)
    files["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            f"{urls}\n</urlset>\n")
    files["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {absolute('/sitemap.xml')}\n"
    stale = [path for path in (ROOT / "pages").rglob("index.html")
             if str(path.relative_to(ROOT)) not in files and
             "<!-- Generado por scripts/build.py -->" in path.read_text()]
    if check:
        dirty = [name for name, html in files.items() if not (ROOT / name).is_file() or
                 (ROOT / name).read_text() != html]
        if dirty or stale:
            raise ValueError(f"Regenera el sitio. Archivos desactualizados: {dirty + stale}")
        return
    for name, html in files.items():
        target = ROOT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html)
    for path in stale:
        path.unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate without rewriting generated files")
    args = parser.parse_args()
    validate()
    build_home()
    description = f"Álbumes, EP y singles de {NAME}. Explora sus portadas, canciones y letras."
    page(DISCOGRAPHY, "Discografía", description,
         intro("Discografía", description, NAME) + f'<section aria-label="Lanzamientos">{cards(RELEASES.values(), "h2")}</section>')
    build_lyrics()
    for song in SONGS.values():
        build_song(song)
    for release in RELEASES.values():
        build_release(release)
    build_explore()
    build_about()
    home_link = link("/", "Volver al inicio", ' class="button primary"')
    page("/404.html", "Página no encontrada", "La dirección solicitada no está disponible.",
         intro("Página no encontrada", "Puedes volver al inicio o buscar una canción.") +
         f'<div class="actions">{home_link}{link(LYRICS, "Ver letras")}</div>',
         indexable=False)
    validate_links()
    output(args.check)
    print(f"{len(PAGES)} páginas verificadas · {len(SONGS)} canciones · {len(RELEASES)} lanzamientos")


if __name__ == "__main__":
    main()
