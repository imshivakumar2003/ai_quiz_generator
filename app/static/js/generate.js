/**
 * Quiz Generation Form Interactions & Modal Loader
 */
document.addEventListener('DOMContentLoaded', () => {
    const generateForm = document.getElementById('generateForm');
    const generateSubmitBtn = document.getElementById('generateSubmitBtn');
    const generationModal = document.getElementById('generationModal');
    const generationStatusText = document.getElementById('generationStatusText');
    const docSelect = document.getElementById('documentSelect');

    if (!generateForm) return;

    generateForm.addEventListener('submit', (e) => {
        if (!docSelect || !docSelect.value) {
            e.preventDefault();
            showToast('Please select a source document first.', 'warning');
            return;
        }

        // Show generation modal
        if (generationModal) {
            generationModal.classList.remove('hidden');
            generateSubmitBtn.disabled = true;

            // Simulate progress stages
            setTimeout(() => {
                const s1 = document.getElementById('mStep1');
                const s2 = document.getElementById('mStep2');
                if (s1 && s2) {
                    s1.classList.remove('active');
                    s1.classList.add('done');
                    s2.classList.add('active');
                    if (generationStatusText) {
                        generationStatusText.textContent = 'Generating grounded MCQs with Ollama...';
                    }
                }
            }, 1200);

            setTimeout(() => {
                const s2 = document.getElementById('mStep2');
                const s3 = document.getElementById('mStep3');
                if (s2 && s3) {
                    s2.classList.remove('active');
                    s2.classList.add('done');
                    s3.classList.add('active');
                    if (generationStatusText) {
                        generationStatusText.textContent = 'Verifying questions with Pydantic validator...';
                    }
                }
            }, 3000);
        }
    });
});
