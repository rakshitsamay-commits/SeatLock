"use strict";

const $ = id => document.getElementById(id);
let movies, shows, movie, show, holdSeconds;
let hold = null;
let booking = null;
let pending = null; // Keep the original key and body if a reply is lost.
let busy = false;
let revision = 0;
let serverOffset = 0;
let lastMap = [];

function warn(message = "") {
  $("warning").textContent = message;
  $("warning").hidden = !message;
}

async function get(path) {
  const response = await fetch(path, {cache: "no-store"});
  if (!response.ok) throw new Error("Could not load the cinema data.");
  return response.json();
}

function timeLabel(show) {
  const [hour, minutes] = show.starts_at.split(":").map(Number);
  return (hour % 12 || 12) + ":" + String(minutes).padStart(2, "0") + (hour < 12 ? " AM" : " PM");
}

function chooseMovie(item) {
  movie = item;
  const choices = shows.filter(s => s.movie_id === item.id);
  $("times").replaceChildren();
  for (const choice of choices) {
    const button = document.createElement("button");
    button.textContent = timeLabel(choice);
    button.onclick = () => chooseShow(choice);
    button.dataset.id = choice.id;
    $("times").append(button);
  }
  chooseShow(choices[0]);
}

function chooseShow(item) {
  show = item;
  warn();
  $("message").textContent = "";
  $("map").replaceChildren();
  lastMap = [];
  paint();
  refresh();
}

function paint() {
  const locked = Boolean(pending || hold || booking);
  for (const button of $("movies").children) {
    button.disabled = locked;
    button.setAttribute("aria-pressed", Number(button.dataset.id) === movie.id);
  }
  for (const button of $("times").children) {
    button.disabled = locked;
    button.setAttribute("aria-pressed", Number(button.dataset.id) === show.id);
  }
  $("movie").textContent = movie.title;
  $("time").textContent = timeLabel(show);
  $("screen").textContent = "Screen " + show.screen;
  $("price").textContent = "₹" + show.price_inr;
  $("seat").textContent = hold?.seat || booking?.seat || "Select a seat";
  $("seat").classList.toggle("chosen", Boolean(hold || booking));
  $("receipt").hidden = !booking;
  $("booking-id").textContent = booking?.booking_id || "";
  $("another").hidden = !booking;
  $("cancel").hidden = !hold || Boolean(pending);
  $("confirm").hidden = Boolean(booking || pending);
  $("confirm").disabled = !hold;
  $("retry").hidden = !pending || busy;
  $("hint").classList.toggle("ticking", Boolean(hold));
  if (!hold) {
    const duration = holdSeconds % 60 ? holdSeconds + "s" : holdSeconds / 60 + " min";
    $("hint").textContent = locked ? "" : "Select a seat to hold it for " + duration + ".";
  }
  drawSeats(locked);
  countdown();
}

function drawSeats(locked) {
  const available = lastMap.filter(s => s.state === "AVAILABLE").length;
  $("availability").textContent = lastMap.length ? available + " of " + lastMap.length + " available" : "Loading…";
  $("availability").classList.toggle("live", lastMap.length > 0);
  // Reuse the same buttons during polling so keyboard focus stays on the seat.
  for (const {seat, state} of lastMap) {
    let button = $("seat-" + seat);
    if (!button) {
      const letter = seat[0];
      if (!$("row-" + letter)) {
        const row = document.createElement("div");
        row.id = "row-" + letter;
        row.className = "row";
        row.innerHTML = "<span>" + letter + "</span><span>" + letter + "</span>";
        $("map").append(row);
      }
      button = document.createElement("button");
      button.id = "seat-" + seat;
      button.onclick = () => submit("hold", seat);
      $("row-" + letter).lastChild.before(button);
    }
    const selected = hold?.seat === seat;
    button.className = "chair " + (selected ? "SELECTED" : state);
    button.textContent = state === "CONFIRMED" ? "×" : seat.slice(1);
    button.setAttribute("aria-label", seat + " " + (selected ? "selected" : state.toLowerCase()));
    button.disabled = locked || state !== "AVAILABLE";
  }
}

async function refresh() {
  if (!show || pending) return;
  const current = ++revision;
  try {
    const snapshot = await get("/shows/" + show.id + "/seats");
    if (current !== revision) return; // Ignore older responses after a switch or POST.
    serverOffset = snapshot.server_time - performance.now() / 1000;
    lastMap = snapshot.seats;
    if (hold && !lastMap.some(s => s.seat === hold.seat && s.state === "HELD")) {
      hold = null;
      warn("Your hold has ended. Choose an available seat.");
    }
    paint();
  } catch {
    if (current !== revision) return;
    $("availability").textContent = "Refresh failed · retrying";
    $("availability").classList.remove("live");
  }
}

function countdown() {
  if (!hold) return;
  const seconds = Math.ceil(hold.expires_at - (performance.now() / 1000 + serverOffset));
  const pad = number => String(number).padStart(2, "0");
  $("hint").textContent = "Time remaining  " + pad(Math.floor(seconds / 60)) + ":" + pad(seconds % 60);
  if (seconds <= 0) {
    $("hint").textContent = "Checking reservation…";
    if (pending) return; // A confirmation may already have committed.
    hold = null;
    warn("The hold expired. Select an available seat to try again.");
    paint();
    refresh();
  }
}

function submit(action, seat) {
  if (pending) return;
  const body = {show_id: show.id, seat};
  if (hold) body.token = hold.token;
  pending = {action, body, key: crypto.randomUUID()};
  sendPending();
}

async function sendPending() {
  if (busy || !pending) return;
  busy = true;
  revision++;
  warn();
  $("message").textContent = "Updating reservation…";
  paint();
  const {action, body, key} = pending;
  try {
    const response = await fetch("/reservations/" + action, {
      method: "POST", headers: {"Content-Type": "application/json", "Idempotency-Key": key},
      body: JSON.stringify(body), signal: AbortSignal.timeout(30000)
    });
    const data = await response.json();
    if (response.status >= 500) throw new Error();
    pending = null;
    $("message").textContent = "";
    if (!response.ok) {
      if (response.status === 409) hold = null;
      warn(data.detail || "Could not update this seat.");
    } else {
      serverOffset = Number(response.headers.get("X-Server-Time")) - performance.now() / 1000;
      hold = action === "hold" ? data : null;
      booking = action === "confirm" ? data : null;
      const changed = lastMap.find(s => s.seat === body.seat);
      if (changed) changed.state = data.state;
      if (booking) $("message").textContent = "✓ Booking confirmed";
      if (action === "cancel") $("message").textContent = "Reservation cancelled.";
      if (hold && window.innerWidth <= 800) document.querySelector("aside").scrollIntoView();
    }
  } catch {
    $("message").textContent = "";
    warn("No reliable reply. Retry this request to check its outcome.");
  } finally {
    busy = false;
    paint();
    refresh();
  }
}

$("guide").onclick = () => $("help").showModal();
$("confirm").onclick = () => submit("confirm", hold.seat);
$("cancel").onclick = () => submit("cancel", hold.seat);
$("retry").onclick = sendPending;
$("another").onclick = () => {
  booking = null;
  chooseShow(show);
};

async function start() {
  const health = await get("/health");
  holdSeconds = health.hold_seconds;
  movies = await get("/movies");
  shows = await get("/shows");
  for (const item of movies) {
    const button = document.createElement("button");
    button.className = "film";
    button.dataset.id = item.id;
    button.style.setProperty("--strip", (item.id - 1) * 50 + "%");
    button.innerHTML = '<span class="check" aria-hidden="true">✓</span><b></b><small><span></span></small>';
    button.querySelector("b").textContent = item.title;
    button.querySelector("small span").textContent = item.genre + "   ·   ";
    button.querySelector("small").append(Math.floor(item.minutes / 60) + "h " + item.minutes % 60 + "m");
    button.onclick = () => chooseMovie(item);
    $("movies").append(button);
  }
  chooseMovie(movies[0]);
  setInterval(refresh, 4000);
  setInterval(countdown, 250);
}

start().catch(() => warn("Unable to load shows. Check the connection and reload this page."));
