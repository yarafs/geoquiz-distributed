// ===== Screens =====
const startScreen = document.getElementById("start-screen");
const questionScreen = document.getElementById("question-screen");

// ===== Start form =====
const startForm = document.getElementById("start-form");

// Runs when the player clicks "Começar"
startForm.addEventListener("submit", function (event) {
  // A form normally reloads the page when submitted; this stops that
  event.preventDefault();

  // Hide the start screen and show the question screen
  startScreen.hidden = true;
  questionScreen.hidden = false;
});