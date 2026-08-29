/**
 * Upload Page Interactions - Drag and drop with AJAX upload & staged processing
 */
document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');
    const uploadForm = document.getElementById('uploadForm');
    const filePreview = document.getElementById('filePreview');
    const fileName = document.getElementById('fileName');
    const fileSize = document.getElementById('fileSize');
    const fileTypeIcon = document.getElementById('fileTypeIcon');
    const removeFileBtn = document.getElementById('removeFileBtn');
    const submitUploadBtn = document.getElementById('submitUploadBtn');
    const processingSection = document.getElementById('processingSection');
    const progressBar = document.getElementById('progressBar');

    if (!dropZone || !fileInput) return;

    // Click dropZone to open file dialog
    dropZone.addEventListener('click', () => fileInput.click());

    // Drag and Drop Events
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.add('dragover');
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.remove('dragover');
        });
    });

    // Handle Drop
    dropZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            fileInput.files = files;
            handleFileSelected(files[0]);
        }
    });

    // Handle Standard Browse File
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFileSelected(fileInput.files[0]);
        }
    });

    // Handle Remove File
    removeFileBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        fileInput.value = '';
        filePreview.classList.add('hidden');
        dropZone.classList.remove('hidden');
        submitUploadBtn.disabled = true;
    });

    function handleFileSelected(file) {
        const allowedExts = ['pdf', 'docx', 'txt'];
        const ext = file.name.split('.').pop().toLowerCase();

        if (!allowedExts.includes(ext)) {
            showToast(`Unsupported file format '.${ext}'. Please upload PDF, DOCX, or TXT.`, 'danger');
            fileInput.value = '';
            return;
        }

        const maxBytes = 16 * 1024 * 1024;
        if (file.size > maxBytes) {
            showToast('File size exceeds the 16 MB limit.', 'danger');
            fileInput.value = '';
            return;
        }

        // Update preview
        fileName.textContent = file.name;
        fileSize.textContent = formatBytes(file.size);

        if (ext === 'pdf') {
            fileTypeIcon.innerHTML = '<i class="fa-solid fa-file-pdf text-red"></i>';
        } else if (ext === 'docx') {
            fileTypeIcon.innerHTML = '<i class="fa-solid fa-file-word text-blue"></i>';
        } else {
            fileTypeIcon.innerHTML = '<i class="fa-solid fa-file-lines text-muted"></i>';
        }

        dropZone.classList.add('hidden');
        filePreview.classList.remove('hidden');
        submitUploadBtn.disabled = false;
    }

    function formatBytes(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    // AJAX Form Submission with staged progress
    uploadForm.addEventListener('submit', (e) => {
        e.preventDefault();
        if (!fileInput.files.length) return;

        const formData = new FormData(uploadForm);
        submitUploadBtn.disabled = true;
        submitUploadBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing Document...';
        processingSection.classList.remove('hidden');

        // Step 1: Uploading
        setStep(1, 'active');
        progressBar.style.width = '30%';

        const xhr = new XMLHttpRequest();
        xhr.open('POST', uploadForm.action, true);
        xhr.setRequestHeader('X-Requested-With', 'XMLHttpRequest');

        xhr.upload.onprogress = (event) => {
            if (event.lengthComputable) {
                const percent = Math.round((event.loaded / event.total) * 30);
                progressBar.style.width = `${percent}%`;
            }
        };

        xhr.onload = () => {
            if (xhr.status === 200) {
                setStep(1, 'done');
                setStep(2, 'active');
                progressBar.style.width = '70%';

                setTimeout(() => {
                    setStep(2, 'done');
                    setStep(3, 'active');
                    progressBar.style.width = '95%';

                    setTimeout(() => {
                        try {
                            const res = JSON.parse(xhr.responseText);
                            setStep(3, 'done');
                            progressBar.style.width = '100%';
                            window.location.href = res.redirect_url;
                        } catch (err) {
                            window.location.href = '/documents';
                        }
                    }, 600);
                }, 600);
            } else {
                let errMsg = 'Document processing failed.';
                try {
                    const res = JSON.parse(xhr.responseText);
                    if (res.error) errMsg = res.error;
                } catch (e) {}
                showToast(errMsg, 'danger');
                submitUploadBtn.disabled = false;
                submitUploadBtn.innerHTML = '<i class="fa-solid fa-arrow-up-from-bracket"></i> Upload & Process Document';
                processingSection.classList.add('hidden');
            }
        };

        xhr.onerror = () => {
            showToast('Network error during file upload.', 'danger');
            submitUploadBtn.disabled = false;
            submitUploadBtn.innerHTML = '<i class="fa-solid fa-arrow-up-from-bracket"></i> Upload & Process Document';
            processingSection.classList.add('hidden');
        };

        xhr.send(formData);
    });

    function setStep(stepNum, status) {
        const step = document.getElementById(`step${stepNum}`);
        if (!step) return;
        step.className = `step-item ${status}`;
        if (status === 'done') {
            step.querySelector('.step-dot').innerHTML = '';
        }
    }
});
