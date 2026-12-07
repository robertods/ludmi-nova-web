const filters = document.querySelector("[data-filters]");

if (filters) {
  const results = document.querySelector("#resultados");
  const fields = [...filters.querySelectorAll("select")];
  const search = filters.elements.namedItem("title");
  const normalize = (text) => text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().trim();
  const songs = [...document.querySelectorAll("[data-song]")].map((row) => ({
    row,
    title: normalize(row.querySelector("a").textContent),
    facets: JSON.parse(row.dataset.song),
  }));

  function applyFilters() {
    const query = normalize(search.value);
    let count = 0;
    for (const song of songs) {
      const visible = song.title.includes(query) && fields.every((field) =>
        !field.value || song.facets[field.name].includes(field.value)
      );
      song.row.hidden = !visible;
      count += Number(visible);
    }
    results.textContent = {
      0: "No encontramos canciones con esos filtros.",
      1: "1 canción",
    }[count] ?? `${count} canciones`;
  }

  function applyFragment() {
    search.value = "";
    const params = new URLSearchParams(location.hash.slice(1));
    for (const field of fields) {
      const value = params.get(field.name);
      field.value = [...field.options].some((option) => option.value === value) ? value : "";
    }
    applyFilters();
  }

  filters.addEventListener("input", applyFilters);
  filters.querySelector("[data-clear-filters]").addEventListener("click", () => {
    const params = new URLSearchParams(location.hash.slice(1));
    if (fields.some((field) => params.has(field.name))) {
      history.replaceState(null, "", location.pathname + location.search);
    }
    applyFragment();
  });
  filters.addEventListener("submit", (event) => event.preventDefault());
  window.addEventListener("hashchange", applyFragment);
  filters.hidden = false;
  results.hidden = false;
  applyFragment();
}

const carousel = document.querySelector("[data-release-carousel]");

if (carousel) {
  const track = carousel.querySelector(".release-track");
  const slides = [...track.querySelectorAll(".card")];
  const controls = carousel.querySelector(".release-controls");
  const previous = controls.querySelector("[data-prev]");
  const next = controls.querySelector("[data-next]");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  let active = 0;
  let target = null;
  let drag = null;
  let suppressClick = false;

  function slideCenter(slide) {
    const bounds = slide.getBoundingClientRect();
    return bounds.left + bounds.width / 2;
  }

  function centerOffset(slide) {
    const bounds = track.getBoundingClientRect();
    return slideCenter(slide) - bounds.left - track.clientWidth / 2;
  }

  function updateSlides() {
    active = slides.reduce((nearest, slide, index) =>
      Math.abs(centerOffset(slide)) < Math.abs(centerOffset(slides[nearest])) ? index : nearest, 0);
    slides.forEach((slide, index) => {
      slide.dataset.side = index < active ? "before" : index > active ? "after" : "center";
    });
    previous.disabled = (target ?? active) === 0;
    next.disabled = (target ?? active) === slides.length - 1;
  }

  function select(index) {
    target = Math.max(0, Math.min(slides.length - 1, index));
    const offset = centerOffset(slides[target]);
    if (Math.abs(offset) < 1) {
      target = null;
      updateSlides();
      return;
    }
    track.scrollTo({
      left: track.scrollLeft + offset,
      behavior: reducedMotion.matches ? "instant" : "smooth",
    });
    updateSlides();
  }

  previous.addEventListener("click", () => select((target ?? active) - 1));
  next.addEventListener("click", () => select((target ?? active) + 1));
  track.addEventListener("scroll", updateSlides, { passive: true });
  track.addEventListener("scrollend", () => {
    target = null;
    updateSlides();
  });
  track.addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    select((target ?? active) + (event.key === "ArrowLeft" ? -1 : 1));
  });

  track.addEventListener("dragstart", (event) => event.preventDefault());
  track.addEventListener("pointerdown", (event) => {
    target = null;
    if (event.pointerType !== "mouse" || event.button !== 0) return;
    suppressClick = false;
    drag = { x: event.clientX, left: track.scrollLeft };
  });
  track.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const distance = event.clientX - drag.x;
    if (!suppressClick && Math.abs(distance) < 8) return;
    if (!suppressClick) {
      track.setPointerCapture(event.pointerId);
      track.classList.add("is-dragging");
      suppressClick = true;
    }
    track.scrollLeft = drag.left - distance;
  });
  function finishDrag() {
    drag = null;
    if (track.classList.contains("is-dragging")) {
      updateSlides();
      track.classList.remove("is-dragging");
      select(active);
    }
  }
  track.addEventListener("pointerup", finishDrag);
  track.addEventListener("pointercancel", finishDrag);
  track.addEventListener("pointerleave", (event) => {
    if (!track.hasPointerCapture(event.pointerId)) finishDrag();
  });
  track.addEventListener("click", (event) => {
    if (!suppressClick || !event.detail) return;
    event.preventDefault();
    suppressClick = false;
  }, { capture: true });

  controls.hidden = slides.length < 2;
  updateSlides();
}

const coverTrigger = document.querySelector("[data-cover-trigger]");
const coverDialog = document.querySelector(".cover-dialog");

if (coverTrigger && typeof coverDialog?.showModal === "function") {
  coverTrigger.setAttribute("aria-haspopup", "dialog");
  coverTrigger.addEventListener("click", (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    coverDialog.querySelector("img").src = coverTrigger.href;
    coverDialog.showModal();
  });
  coverDialog.addEventListener("click", (event) => {
    if (event.target === coverDialog) coverDialog.close();
  });
}

const songShare = document.querySelector("[data-song-share]");

if (songShare) {
  const button = songShare.querySelector("button");
  const status = songShare.querySelector('[role="status"]');
  const url = document.querySelector('link[rel="canonical"]').href;

  button.addEventListener("click", async () => {
    status.textContent = "";
    if (navigator.share) {
      try {
        await navigator.share({ title: document.title, url });
        return;
      } catch (error) {
        if (error.name === "AbortError") return;
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      status.textContent = "Enlace copiado.";
    } catch {
      window.prompt("Copiá el enlace de la canción", url);
    }
  });
  songShare.hidden = false;
}
