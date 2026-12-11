// ===== Game rules shown on the page (same values as config.py) =====
const LEVEL_NAMES = {
  facil: 'fácil',
  medio: 'médio',
  dificil: 'difícil',
  final: 'final',
};
const LEVEL_POINTS = { facil: 50, medio: 100, dificil: 300, final: 1000 };

// ===== Screens =====
const startScreen = document.getElementById('start-screen');
const questionScreen = document.getElementById('question-screen');

// ===== Start screen elements =====
const startForm = document.getElementById('start-form');
const nicknameInput = document.getElementById('nickname-input');
const startError = document.getElementById('start-error');

// ===== Question screen elements =====
const playerName = document.getElementById('player-name');
const playerScore = document.getElementById('player-score');
const progressItems = document.querySelectorAll('#progress .progress-item');
const questionInfo = document.getElementById('question-info');
const questionText = document.getElementById('question-text');
const optionLabels = document.querySelectorAll('#question-options .option');

// The game the player is in (filled after the server creates it)
let currentGame = null;

// Fills the question screen with the data that came from the server
function showQuestion(game) {
  const question = game.pergunta;

  // Player name and score
  // textContent (and not innerHTML) so a nickname is always shown as plain text
  playerName.textContent = game.jogador;
  playerScore.textContent = game.pontuacao;

  // Progress strip: questions before the current one are "answered"
  progressItems.forEach(function (item, index) {
    const questionNumber = index + 1;
    item.classList.toggle('answered', questionNumber < question.ordem);
    item.classList.toggle('current', questionNumber === question.ordem);
  });

  // Small grey line and the question itself
  const levelName = LEVEL_NAMES[question.nivel];
  const levelPoints = LEVEL_POINTS[question.nivel];
  questionInfo.textContent = `${question.ordem}. (${levelName}, ${levelPoints} pontos + bônus)`;
  questionText.textContent = question.enunciado;

  // The 4 options: the HTML already has 4 labels, we only change their text
  const letters = ['a', 'b', 'c', 'd'];
  optionLabels.forEach(function (label, index) {
    const letter = letters[index];
    const radio = label.querySelector('input');
    const text = label.querySelector('span');

    radio.value = letter;
    radio.checked = false;
    text.textContent = `${letter}) ${question.alternativas[letter]}`;
  });

  // Swap screens
  startScreen.hidden = true;
  questionScreen.hidden = false;
}

// Runs when the player clicks "Começar" (or presses Enter in the name field)
startForm.addEventListener('submit', async function (event) {
  // A form normally reloads the page when submitted; this stops that
  event.preventDefault();
  startError.textContent = '';

  try {
    // Ask the server (through the load balancer) to create a new game
    const response = await fetch('/jogos', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nickname: nicknameInput.value.trim() }),
    });
    const data = await response.json();

    // 201 = game created; anything else comes with an error message (e.g. 409, name already used)
    if (response.status !== 201) {
      startError.textContent = data.erro || 'Não foi possível começar o jogo.';
      return;
    }

    currentGame = data;
    showQuestion(currentGame);
  } catch (error) {
    // The server could not be reached at all (system not running, network down...)
    startError.textContent = 'Não foi possível conectar ao servidor.';
  }
});
