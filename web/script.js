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
const resultBanner = document.getElementById('result-banner');
const playerName = document.getElementById('player-name');
const playerScore = document.getElementById('player-score');
const progressItems = document.querySelectorAll('#progress .progress-item');
const questionInfo = document.getElementById('question-info');
const questionText = document.getElementById('question-text');
const optionLabels = document.querySelectorAll('#question-options .option');
const questionError = document.getElementById('question-error');
const questionActions = document.getElementById('question-actions');
const answerButton = document.getElementById('answer-button');

// ===== End of game elements =====
const gameOver = document.getElementById('game-over');
const gameOverText = document.getElementById('game-over-text');
const playAgainButton = document.getElementById('play-again-button');

// The game id only comes in the first response (POST /jogos), so we keep it here
let gameId = null;

// The question on the screen right now (used to show the correct answer later)
let currentQuestion = null;

// Fills the question screen with the data that came from the server
function showQuestion(game) {
  const question = game.pergunta;
  currentQuestion = question;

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
    radio.disabled = false;
    label.classList.remove('correct', 'wrong');
    text.textContent = `${letter}) ${question.alternativas[letter]}`;
  });

  // Clean what was left from the previous question
  questionError.textContent = '';
  questionActions.hidden = false;
  gameOver.hidden = true;

  // Swap screens
  startScreen.hidden = true;
  questionScreen.hidden = false;
}

// After a wrong answer: marks the options like a corrected exam
function showCorrection(chosenLetter, correctLetter) {
  optionLabels.forEach(function (label) {
    const radio = label.querySelector('input');
    radio.disabled = true; // the game is over, no more choosing

    if (radio.value === correctLetter) {
      label.classList.add('correct');
    } else if (radio.value === chosenLetter) {
      label.classList.add('wrong');
    }
  });
}

// Shows the end of the game: hides "Ajudas" + "Responder" and shows the message
function showGameOver(message) {
  resultBanner.hidden = true;
  questionActions.hidden = true;
  gameOverText.textContent = message;
  gameOver.hidden = false;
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

    gameId = data.partida_id;
    resultBanner.hidden = true;
    showQuestion(data);
  } catch (error) {
    // The server could not be reached at all (system not running, network down...)
    startError.textContent = 'Não foi possível conectar ao servidor.';
  }
});

// Runs when the player clicks "Responder"
answerButton.addEventListener('click', async function () {
  // Which option is checked? (null if none)
  const checked = document.querySelector(
    '#question-options input[name="answer"]:checked',
  );
  if (!checked) {
    questionError.textContent = 'Escolha uma alternativa antes de responder.';
    return;
  }
  questionError.textContent = '';

  // Disable the button while waiting, so a double click doesn't send twice
  answerButton.disabled = true;

  try {
    const response = await fetch(`/jogos/${gameId}/resposta`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ordem: currentQuestion.ordem,
        alternativa: checked.value,
      }),
    });
    const result = await response.json();

    if (response.status !== 200) {
      questionError.textContent =
        result.erro || 'Não foi possível enviar a resposta.';
      return;
    }

    const correctLetter = result.correta;
    const correctText = currentQuestion.alternativas[correctLetter];

    if (!result.acertou) {
      // Wrong answer: game over, show the correction on the sheet
      showCorrection(checked.value, correctLetter);
      showGameOver(
        `Resposta errada. Fim de jogo com ${result.pontuacao} pontos.`,
      );
      return;
    }

    if (result.status === 'vencedor') {
      // Correct answer on the final question
      showGameOver(
        `Parabéns, você acertou todas as perguntas! Pontuação final: ${result.pontuacao}.`,
      );
      return;
    }

    // Correct answer: next question right away, with the green line on top
    const basePoints = result.pontos_obtidos - result.bonus;
    const answeredNumber = currentQuestion.ordem;
    showQuestion(result);
    resultBanner.textContent =
      `Resposta correta! A pergunta ${answeredNumber} era ${correctLetter}) ${correctText}. ` +
      `+${result.pontos_obtidos} pontos (${basePoints} + ${result.bonus} de bônus)`;
    resultBanner.hidden = false;
  } catch (error) {
    questionError.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    // Runs in every case above (even after "return"), so the button always comes back
    answerButton.disabled = false;
  }
});

// "Jogar novamente": back to the start screen with an empty name field
playAgainButton.addEventListener('click', function () {
  gameId = null;
  currentQuestion = null;
  nicknameInput.value = '';
  questionScreen.hidden = true;
  startScreen.hidden = false;
  nicknameInput.focus();
});
