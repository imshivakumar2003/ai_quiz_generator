/**
 * Interactive Candidate Quiz Runner
 */
document.addEventListener('DOMContentLoaded', () => {
    const questionCards = document.querySelectorAll('.question-card');
    const totalQuestions = questionCards.length;
    if (totalQuestions === 0) return;

    let currentIndex = 0;
    let isSingleQuestionMode = true;
    let secondsElapsed = 0;

    // DOM Elements
    const prevBtn = document.getElementById('prevBtn');
    const nextBtn = document.getElementById('nextBtn');
    const submitQuizBtn = document.getElementById('submitQuizBtn');
    const toggleViewBtn = document.getElementById('toggleViewBtn');
    const answeredCountEl = document.getElementById('answeredCount');
    const progressPercentEl = document.getElementById('progressPercent');
    const quizProgressBar = document.getElementById('quizProgressBar');
    const paletteButtons = document.querySelectorAll('.palette-btn');
    const quizForm = document.getElementById('quizForm');
    const timeTakenInput = document.getElementById('timeTakenInput');
    const quizTimerEl = document.getElementById('quizTimer');

    const submitConfirmModal = document.getElementById('submitConfirmModal');
    const cancelSubmitBtn = document.getElementById('cancelSubmitBtn');
    const confirmSubmitBtn = document.getElementById('confirmSubmitBtn');
    const submitModalWarning = document.getElementById('submitModalWarning');

    // Start Timer
    const timerInterval = setInterval(() => {
        secondsElapsed++;
        if (timeTakenInput) timeTakenInput.value = secondsElapsed;
        if (quizTimerEl) {
            const mins = Math.floor(secondsElapsed / 60);
            const secs = secondsElapsed % 60;
            quizTimerEl.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        }
    }, 1000);

    // Initialize Option Click Interactions
    document.querySelectorAll('.option-item').forEach(item => {
        item.addEventListener('click', (e) => {
            const radio = item.querySelector('.option-radio');
            if (radio) {
                radio.checked = true;
                // Highlight option
                const parentGroup = item.closest('.options-group');
                parentGroup.querySelectorAll('.option-item').forEach(opt => opt.classList.remove('selected'));
                item.classList.add('selected');

                updateProgress();
            }
        });
    });

    // Navigation Buttons
    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            if (currentIndex > 0) {
                showQuestion(currentIndex - 1);
            }
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            if (currentIndex < totalQuestions - 1) {
                showQuestion(currentIndex + 1);
            }
        });
    }

    // Palette Jump Buttons
    paletteButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetIdx = parseInt(btn.getAttribute('data-index'), 10);
            if (!isNaN(targetIdx)) {
                if (!isSingleQuestionMode) {
                    toggleViewMode();
                }
                showQuestion(targetIdx);
            }
        });
    });

    // Toggle Single vs All View
    if (toggleViewBtn) {
        toggleViewBtn.addEventListener('click', toggleViewMode);
    }

    function toggleViewMode() {
        isSingleQuestionMode = !isSingleQuestionMode;
        if (isSingleQuestionMode) {
            toggleViewBtn.innerHTML = '<i class="fa-solid fa-list"></i> View All Questions';
            showQuestion(currentIndex);
            if (prevBtn) prevBtn.classList.remove('hidden');
            if (nextBtn) nextBtn.classList.remove('hidden');
        } else {
            toggleViewBtn.innerHTML = '<i class="fa-solid fa-clone"></i> Paginated View';
            questionCards.forEach(card => card.classList.remove('hidden'));
            if (prevBtn) prevBtn.classList.add('hidden');
            if (nextBtn) nextBtn.classList.add('hidden');
            if (submitQuizBtn) submitQuizBtn.classList.remove('hidden');
        }
    }

    function showQuestion(index) {
        if (!isSingleQuestionMode) return;
        currentIndex = index;

        questionCards.forEach((card, idx) => {
            if (idx === index) {
                card.classList.remove('hidden');
            } else {
                card.classList.add('hidden');
            }
        });

        // Update Palette Active State
        paletteButtons.forEach((btn, idx) => {
            if (idx === index) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });

        // Controls state
        if (prevBtn) prevBtn.disabled = (currentIndex === 0);
        if (currentIndex === totalQuestions - 1) {
            if (nextBtn) nextBtn.classList.add('hidden');
            if (submitQuizBtn) submitQuizBtn.classList.remove('hidden');
        } else {
            if (nextBtn) nextBtn.classList.remove('hidden');
            if (submitQuizBtn) submitQuizBtn.classList.add('hidden');
        }
    }

    function updateProgress() {
        let answered = 0;
        questionCards.forEach((card, idx) => {
            const hasChecked = card.querySelector('input[type="radio"]:checked');
            const palBtn = paletteButtons[idx];
            if (hasChecked) {
                answered++;
                if (palBtn) palBtn.classList.add('answered');
            } else {
                if (palBtn) palBtn.classList.remove('answered');
            }
        });

        if (answeredCountEl) answeredCountEl.textContent = answered;
        const percent = Math.round((answered / totalQuestions) * 100);
        if (progressPercentEl) progressPercentEl.textContent = `${percent}%`;
        if (quizProgressBar) quizProgressBar.style.width = `${percent}%`;
    }

    // Submit Handling & Modal Validation
    if (quizForm) {
        quizForm.addEventListener('submit', (e) => {
            e.preventDefault();

            let answered = 0;
            questionCards.forEach(card => {
                if (card.querySelector('input[type="radio"]:checked')) answered++;
            });

            const unanswered = totalQuestions - answered;
            if (unanswered > 0) {
                if (submitModalWarning) {
                    submitModalWarning.textContent = `You still have ${unanswered} unanswered question${unanswered > 1 ? 's' : ''}. Are you sure you want to submit?`;
                }
            } else {
                if (submitModalWarning) {
                    submitModalWarning.textContent = `All ${totalQuestions} questions answered. Ready to submit for immediate scoring?`;
                }
            }

            if (submitConfirmModal) {
                submitConfirmModal.classList.remove('hidden');
            } else {
                submitFormDirect();
            }
        });
    }

    if (cancelSubmitBtn) {
        cancelSubmitBtn.addEventListener('click', () => {
            if (submitConfirmModal) submitConfirmModal.classList.add('hidden');
        });
    }

    if (confirmSubmitBtn) {
        confirmSubmitBtn.addEventListener('click', submitFormDirect);
    }

    function submitFormDirect() {
        clearInterval(timerInterval);
        if (confirmSubmitBtn) {
            confirmSubmitBtn.disabled = true;
            confirmSubmitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Submitting...';
        }
        if (submitQuizBtn) {
            submitQuizBtn.disabled = true;
            submitQuizBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Submitting...';
        }
        quizForm.submit();
    }

    // Initial Setup
    showQuestion(0);
    updateProgress();
});
