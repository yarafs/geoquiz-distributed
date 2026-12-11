// time the buttons stay disabled after changing screens (avoids double clicks)
const NAV_DELAY_MS = 500;

// --- SCREENS ---
const startScreen = document.getElementById('start-screen');
const questionScreen = document.getElementById('question-screen');

// --- START SCREEN ---
const startForm = document.getElementById('start-form');
const nicknameInput = document.getElementById('nickname-input');
const startError = document.getElementById('start-error');
const rankingButton = document.getElementById('ranking-button');

// --- RANKING SCREEN ---
const rankingScreen = document.getElementById('ranking-screen');
const rankingList = document.getElementById('ranking-list');
const rankingEmpty = document.getElementById('ranking-empty');
const rankingBackButton = document.getElementById('ranking-back-button');

// --- QUESTION SCREEN ---
const resultBanner = document.getElementById('result-banner');
const playerName = document.getElementById('player-name');
const playerScore = document.getElementById('player-score');
const progressItems = document.querySelectorAll('#progress .progress-item');
const questionText = document.getElementById('question-text');
const optionLabels = document.querySelectorAll('#question-options .option');
const questionError = document.getElementById('question-error');
const questionActions = document.getElementById('question-actions');
const answerButton = document.getElementById('answer-button');
const helpButtons = document.querySelectorAll('.help-button[data-help]');

// --- WINNER SCREEN ---
const winnerScreen = document.getElementById('winner-screen');
const winnerTitle = document.getElementById('winner-title');
const winnerScore = document.getElementById('winner-score');
const winnerError = document.getElementById('winner-error');
const winnerRankingButton = document.getElementById('winner-ranking-button');
const winnerPlayAgainButton = document.getElementById(
  'winner-play-again-button',
);
const confetti = document.getElementById('confetti');

// --- CONFETTI SETTINGS ---
const CONFETTI_COUNT = 70;
const CONFETTI_COLORS = [
  '#f2c14e',
  '#ffffff',
  '#4caf72',
  '#e2725b',
  '#8fc1ec',
  '#c792ea',
];

// how long the final score takes to count up
const SCORE_COUNT_MS = 800;

// --- GAME OVER ---
const gameOver = document.getElementById('game-over');
const gameOverText = document.getElementById('game-over-text');
const playAgainButton = document.getElementById('play-again-button');

// only comes in the first response (POST /jogos), so we keep it here
let gameId = null;

// question on the screen right now (used to show the correct answer later)
let currentQuestion = null;

// which helps can still be used (comes with every question)
let availableHelps = null;

// fills the question screen with what came from the server
function showQuestion(game) {
  const question = game.pergunta;
  currentQuestion = question;

  playerName.textContent = game.jogador;
  playerScore.textContent = game.pontuacao;

  // questions before the current one are "answered"
  progressItems.forEach(function (item, index) {
    const questionNumber = index + 1;
    item.classList.toggle('answered', questionNumber < question.ordem);
    item.classList.toggle('current', questionNumber === question.ordem);
  });

  questionText.textContent = question.enunciado;

  // the 4 answers are already in the HTML, we only change the text
  const letters = ['a', 'b', 'c', 'd'];
  optionLabels.forEach(function (label, index) {
    const letter = letters[index];
    const radio = label.querySelector('input');
    const text = label.querySelector('span');
    const optionText = question.alternativas[letter];

    radio.value = letter;
    radio.checked = false;
    radio.disabled = false;
    label.classList.remove('correct', 'wrong');
    label.hidden = optionText === undefined;
    text.textContent = `${letter}) ${optionText}`;
  });

  availableHelps = game.ajudas;
  updateHelpButtons();

  // clean what was left from the previous question
  questionError.textContent = '';
  questionActions.hidden = false;
  gameOver.hidden = true;

  startScreen.hidden = true;
  questionScreen.hidden = false;
}

function updateHelpButtons() {
  helpButtons.forEach(function (button) {
    button.disabled = !availableHelps[button.dataset.help];
  });
}

// marks the options
function showCorrection(chosenLetter, correctLetter) {
  optionLabels.forEach(function (label) {
    const radio = label.querySelector('input');
    radio.disabled = true; // game is over, no more choosing :(

    if (radio.value === correctLetter) {
      label.classList.add('correct');
    } else if (radio.value === chosenLetter) {
      label.classList.add('wrong');
    }
  });
}

// hides the footer and shows the end of game message
function showGameOver(message) {
  resultBanner.hidden = true;
  questionActions.hidden = true;
  gameOverText.textContent = message;
  gameOver.hidden = false;
}

// START BUTTON
startForm.addEventListener('submit', async function (event) {
  // stops the form from reloading the page
  event.preventDefault();
  startError.textContent = '';

  try {
    // create a new game
    const response = await fetch('/jogos', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nickname: nicknameInput.value.trim() }),
    });
    const data = await response.json();

    // 201 = created, anything else comes with an error
    if (response.status !== 201) {
      startError.textContent = data.erro || 'Não foi possível começar o jogo.';
      return;
    }

    gameId = data.partida_id;
    resultBanner.hidden = true;
    showQuestion(data);
  } catch (error) {
    // server not reached at all (system off, network down etc)
    startError.textContent = 'Não foi possível conectar ao servidor.';
  }
});

// ANSWER BUTTON
answerButton.addEventListener('click', async function () {
  // null if nothing is checked
  const checked = document.querySelector(
    '#question-options input[name="answer"]:checked',
  );
  if (!checked) {
    questionError.textContent = 'Escolha uma alternativa antes de responder.';
    return;
  }
  questionError.textContent = '';

  // disabled while waiting, so a double click doesn't send twice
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
      // wrong answer: game over, show the correction
      showCorrection(checked.value, correctLetter);
      showGameOver(
        `Resposta errada. Fim de jogo com ${result.pontuacao} pontos.`,
      );
      return;
    }

    if (result.status === 'vencedor') {
      // right answer on the last question
      showWinner(result.jogador, result.pontuacao);
      return;
    }

    // right answer: next question with the green line on top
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
    answerButton.disabled = false;
  }
});

// help buttons
helpButtons.forEach(function (button) {
  button.addEventListener('click', async function () {
    const help = button.dataset.help; // "meio_a_meio", "pulo" or "passe_livre"
    questionError.textContent = '';

    // all disabled while waiting, so nothing is sent twice
    helpButtons.forEach(function (b) {
      b.disabled = true;
    });

    try {
      const response = await fetch(`/jogos/${gameId}/ajuda`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ordem: currentQuestion.ordem, ajuda: help }),
      });
      const result = await response.json();

      if (response.status !== 200) {
        questionError.textContent =
          result.erro || 'Não foi possível usar a ajuda.';
        updateHelpButtons(); // nothing changed, buttons go back to how they were
        return;
      }

      // message for each help (before showQuestion, which replaces currentQuestion)
      let message = '';
      if (help === 'meio_a_meio') {
        message = 'Meio a meio: duas alternativas erradas foram eliminadas.';
      } else if (help === 'pulo') {
        message = 'Pergunta pulada: esta é outra pergunta do mesmo nível.';
      } else {
        const correctText = currentQuestion.alternativas[result.correta];
        message =
          `Passe livre! A pergunta ${currentQuestion.ordem} era ${result.correta}) ${correctText}. ` +
          `+${result.pontos_obtidos} pontos (sem bônus de tempo)`;
      }

      // the server sends the question to show (same, changed or next)
      showQuestion(result);
      resultBanner.textContent = message;
      resultBanner.hidden = false;
    } catch (error) {
      questionError.textContent = 'Não foi possível conectar ao servidor.';
      updateHelpButtons();
    }
  });
});

function randomBetween(min, max) {
  return min + Math.random() * (max - min);
}

// each piece gets its own slice of the width, so no side is left empty
function startConfetti() {
  confetti.replaceChildren();

  for (let i = 0; i < CONFETTI_COUNT; i++) {
    const piece = document.createElement('span');
    piece.className = 'confetti-piece';

    const slice = 100 / CONFETTI_COUNT;
    piece.style.left = `${i * slice + randomBetween(0, slice)}%`;
    piece.style.backgroundColor = CONFETTI_COLORS[i % CONFETTI_COLORS.length];

    // 3 shapes: dot, strip and rectangle
    if (i % 3 === 0) {
      piece.style.width = '9px';
      piece.style.height = '9px';
      piece.style.borderRadius = '50%';
    } else if (i % 3 === 1) {
      piece.style.width = '6px';
      piece.style.height = '14px';
    } else {
      piece.style.width = '10px';
      piece.style.height = '16px';
    }

    // different delays and speeds, so they don't fall together
    piece.style.animationDelay = `${randomBetween(0, 3.5)}s`;
    piece.style.animationDuration = `${randomBetween(3, 5)}s`;

    confetti.append(piece);
  }
}

function stopConfetti() {
  confetti.replaceChildren();
}

// counts from 0 up to finalValue in SCORE_COUNT_MS
function countUp(element, finalValue) {
  const startTime = performance.now();

  function step(now) {
    const progress = Math.min((now - startTime) / SCORE_COUNT_MS, 1);
    // 3760 is written as "3.760"
    element.textContent = Math.round(finalValue * progress).toLocaleString(
      'pt-BR',
    );
    if (progress < 1) {
      requestAnimationFrame(step);
    }
  }
  requestAnimationFrame(step);
}

function showWinner(name, score) {
  winnerTitle.textContent = `Parabéns, ${name}!`;
  winnerError.textContent = '';
  questionScreen.hidden = true;
  winnerScreen.hidden = false;
  startConfetti();
  countUp(winnerScore, score);
}

// disables the button for NAV_DELAY_MS after a screen change
function lockButtonForAMoment(button) {
  button.disabled = true;
  setTimeout(function () {
    button.disabled = false;
  }, NAV_DELAY_MS);
}

function showRanking(players) {
  // clear the rows from last time
  rankingList.replaceChildren();

  players.forEach(function (player, index) {
    // createElement + textContent
    const row = document.createElement('li');
    row.className = 'ranking-item';

    const position = document.createElement('span');
    position.className = 'ranking-position';
    position.textContent = `${index + 1}.`;

    const name = document.createElement('span');
    name.className = 'ranking-name';
    name.textContent = player.nickname;

    const score = document.createElement('span');
    score.className = 'ranking-score';
    score.textContent = `${player.pontuacao} pts`;

    row.append(position, name, score);
    rankingList.append(row);
  });

  // nobody won yet: message instead of an empty list
  rankingEmpty.hidden = players.length > 0;
}

// used by top 10 on the start and winner screens
// button = the one clicked; errorElement = where the error shows up
async function openRanking(button, errorElement) {
  errorElement.textContent = '';
  button.disabled = true;

  try {
    const response = await fetch('/ranking');
    const data = await response.json();

    if (response.status !== 200) {
      errorElement.textContent =
        data.erro || 'Não foi possível carregar o ranking.';
      return;
    }

    showRanking(data.ranking);
    stopConfetti();
    startScreen.hidden = true;
    winnerScreen.hidden = true;
    rankingScreen.hidden = false;
    lockButtonForAMoment(rankingBackButton);
  } catch (error) {
    errorElement.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    button.disabled = false;
  }
}

rankingButton.addEventListener('click', function () {
  openRanking(rankingButton, startError);
});

winnerRankingButton.addEventListener('click', function () {
  openRanking(winnerRankingButton, winnerError);
});

// BACK BUTTON
rankingBackButton.addEventListener('click', function () {
  rankingScreen.hidden = true;
  startScreen.hidden = false;
  lockButtonForAMoment(rankingButton);
});

// PLAY AGAIN BUTTON on the game over screen and the winner screen
function goToStart() {
  gameId = null;
  currentQuestion = null;
  nicknameInput.value = '';
  stopConfetti();
  questionScreen.hidden = true;
  winnerScreen.hidden = true;
  startScreen.hidden = false;
  nicknameInput.focus();
}

playAgainButton.addEventListener('click', goToStart);
winnerPlayAgainButton.addEventListener('click', goToStart);
