// How long "Ver top 10" / "Voltar" stay disabled after a screen change, to avoid double clicks
const NAV_DELAY_MS = 500;

// ===== Screens =====
const startScreen = document.getElementById('start-screen');
const questionScreen = document.getElementById('question-screen');

// ===== Start screen elements =====
const startForm = document.getElementById('start-form');
const nicknameInput = document.getElementById('nickname-input');
const startError = document.getElementById('start-error');
const rankingButton = document.getElementById('ranking-button');

// ===== Ranking screen elements =====
const rankingScreen = document.getElementById('ranking-screen');
const rankingList = document.getElementById('ranking-list');
const rankingEmpty = document.getElementById('ranking-empty');
const rankingBackButton = document.getElementById('ranking-back-button');

// ===== Question screen elements =====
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

// ===== End of game elements =====
const gameOver = document.getElementById('game-over');
const gameOverText = document.getElementById('game-over-text');
const playAgainButton = document.getElementById('play-again-button');

// The game id only comes in the first response (POST /jogos), so we keep it here
let gameId = null;

// The question on the screen right now (used to show the correct answer later)
let currentQuestion = null;

// Which helps can still be used (sent by the server with every question)
let availableHelps = null;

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

  // The question itself
  questionText.textContent = question.enunciado;

  // The 4 options: the HTML already has 4 labels, we only change their text.
  // After "meio a meio" the server sends only 2 options, so the missing ones are hidden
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

  // Help buttons: the server says which helps can still be used
  availableHelps = game.ajudas;
  updateHelpButtons();

  // Clean what was left from the previous question
  questionError.textContent = '';
  questionActions.hidden = false;
  gameOver.hidden = true;

  // Swap screens
  startScreen.hidden = true;
  questionScreen.hidden = false;
}

// Turns each help button on or off, according to availableHelps
function updateHelpButtons() {
  helpButtons.forEach(function (button) {
    button.disabled = !availableHelps[button.dataset.help];
  });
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

// Runs when the player clicks one of the help buttons
helpButtons.forEach(function (button) {
  button.addEventListener('click', async function () {
    const help = button.dataset.help; // "meio_a_meio", "pulo" or "passe_livre"
    questionError.textContent = '';

    // Disable all help buttons while waiting, so nothing is sent twice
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
        updateHelpButtons(); // nothing changed, so the buttons go back to how they were
        return;
      }

      // Message for each help (written before showQuestion, which replaces currentQuestion)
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

      // The server sends the question to show now (same, changed or next one)
      showQuestion(result);
      resultBanner.textContent = message;
      resultBanner.hidden = false;
    } catch (error) {
      questionError.textContent = 'Não foi possível conectar ao servidor.';
      updateHelpButtons();
    }
  });
});

// Disables a button for NAV_DELAY_MS, so a double click can't press it right after a screen change
function lockButtonForAMoment(button) {
  button.disabled = true;
  setTimeout(function () {
    button.disabled = false;
  }, NAV_DELAY_MS);
}

// Fills the ranking list with the players that came from the server
function showRanking(players) {
  // Remove the rows from the last time the ranking was opened
  rankingList.replaceChildren();

  players.forEach(function (player, index) {
    // Each row is built with createElement + textContent (no innerHTML),
    // so a nickname can never be read as HTML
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

  // Nobody won yet: show the message instead of an empty list
  rankingEmpty.hidden = players.length > 0;
}

// "Ver top 10": asks the server for the ranking and opens the ranking screen
rankingButton.addEventListener('click', async function () {
  startError.textContent = '';
  rankingButton.disabled = true;

  try {
    const response = await fetch('/ranking');
    const data = await response.json();

    if (response.status !== 200) {
      startError.textContent =
        data.erro || 'Não foi possível carregar o ranking.';
      return;
    }

    showRanking(data.ranking);
    startScreen.hidden = true;
    rankingScreen.hidden = false;
    lockButtonForAMoment(rankingBackButton); // "Voltar" waits before it can be clicked
  } catch (error) {
    startError.textContent = 'Não foi possível conectar ao servidor.';
  } finally {
    rankingButton.disabled = false;
  }
});

// "Voltar": from the ranking back to the start screen
rankingBackButton.addEventListener('click', function () {
  rankingScreen.hidden = true;
  startScreen.hidden = false;
  lockButtonForAMoment(rankingButton); // "Ver top 10" waits before it can be clicked again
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
