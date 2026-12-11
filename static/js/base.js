console.log("¡JavaScript cargado!");

const spanAnio = document.getElementById("anio");
if (spanAnio) {
  spanAnio.textContent = new Date().getFullYear();
}

const rutaActual = window.location.pathname;
document.querySelectorAll(".navbar .nav-link").forEach((enlace) => {
  const href = enlace.getAttribute("href");
  if (href && href === rutaActual) {
    enlace.classList.add("active");
    enlace.setAttribute("aria-current", "page");
  }
});
