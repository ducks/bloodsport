(() => {
  const root = document.documentElement;
  const os = matchMedia("(prefers-color-scheme: dark)");
  const key = "gpd:scheme";
  let choice;
  try {
    choice = localStorage.getItem(key);
  } catch {}
  function paint() {
    const dark = ["dark", "light"].includes(choice)
      ? choice === "dark"
      : os.matches;
    root.dataset.theme = dark ? "dark" : "light";
    const button = document.getElementById("theme");
    if (button) {
      button.setAttribute(
        "aria-label",
        dark ? "Use light theme" : "Use dark theme",
      );
      button.hidden = false;
    }
  }
  paint();
  os.addEventListener("change", paint);
  document.addEventListener("DOMContentLoaded", () => {
    paint();
    document.getElementById("theme").onclick = () => {
      choice = root.dataset.theme === "dark" ? "light" : "dark";
      try {
        localStorage.setItem(key, choice);
      } catch {}
      paint();
    };
  });
})();
