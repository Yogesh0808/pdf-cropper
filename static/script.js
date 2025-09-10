document.addEventListener("DOMContentLoaded", () => {
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("file-input");
    const convertBtn = document.getElementById("convert-btn");
    const progressSection = document.getElementById("progress-section");
    const progressBar = document.getElementById("progress-bar");
    const progressText = document.getElementById("progress-text");
    const messageDiv = document.getElementById("message");
    
    let selectedFile = null;

    // DRAG & DROP FUNCTIONALITY
    dropzone.addEventListener("click", () => fileInput.click());

    dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
    });

    dropzone.addEventListener("dragleave", (e) => {
        if (!dropzone.contains(e.relatedTarget)) {
            dropzone.classList.remove("dragover");
        }
    });

    dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
        if (e.dataTransfer.files.length) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    // FILE INPUT CHANGE
    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length) {
            handleFile(e.target.files[0]);
        }
    });

    // FILE VALIDATION & UI UPDATE
    function handleFile(file) {
        hideMessage();
        
        if (!file.type.includes('pdf')) {
            showMessage('Only PDF files are supported. Please select a valid PDF file.', 'error');
            resetUploadUI();
            return;
        }
        
        if (file.size > 10 * 1024 * 1024) {
            showMessage('File size exceeds 10MB limit. Please select a smaller file.', 'error');
            resetUploadUI();
            return;
        }
        
        selectedFile = file;
        updateUploadUI(file);
        convertBtn.disabled = false;
    }

    // UPDATE UPLOAD UI WHEN FILE SELECTED
    function updateUploadUI(file) {
        dropzone.classList.add("file-selected");
        dropzone.innerHTML = `
            <div class="upload-icon">✅</div>
            <h3>File Selected</h3>
            <p><strong>${file.name}</strong></p>
            <p>Size: ${formatFileSize(file.size)} • Click to change</p>
        `;
    }

    // RESET UPLOAD UI
    function resetUploadUI() {
        selectedFile = null;
        convertBtn.disabled = true;
        dropzone.classList.remove("file-selected");
        dropzone.innerHTML = `
            <div class="upload-icon">📄</div>
            <h3>Drop PDF here or click to browse</h3>
            <p>Maximum file size: 10MB</p>
        `;
    }

    // FORMAT FILE SIZE
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    // GET SELECTED QUALITY
    function getSelectedQuality() {
        const selected = document.querySelector('input[name="quality"]:checked');
        return selected ? selected.value : 'standard';
    }

    // GET CONVERSION ENDPOINT BASED ON QUALITY
    function getConversionEndpoint(quality) {
        switch (quality) {
            case 'high':
                return '/upload/high/';
            case 'fast':
                return '/upload/fast/';
            default:
                return '/upload/';
        }
    }

    // CONVERT BUTTON CLICK HANDLER
    convertBtn.addEventListener("click", () => {
        if (!selectedFile) {
            showMessage('Please select a PDF file first.', 'error');
            return;
        }

        const quality = getSelectedQuality();
        const endpoint = getConversionEndpoint(quality);
        
        startConversion(selectedFile, endpoint, quality);
    });

    // START CONVERSION PROCESS
    function startConversion(file, endpoint, quality) {
        // Reset UI
        hideMessage();
        convertBtn.disabled = true;
        showProgress();

        const formData = new FormData();
        formData.append("file", file);

        const xhr = new XMLHttpRequest();
        xhr.open("POST", endpoint, true);
        xhr.responseType = "blob";

        // Upload progress tracking
        xhr.upload.onprogress = (e) => {
            if (e.lengthComputable) {
                const percent = Math.floor((e.loaded / e.total) * 100);
                updateProgress(percent);
            }
        };

        // Handle successful response
        xhr.onload = () => {
            hideProgress();
            convertBtn.disabled = false;

            if (xhr.status === 200 && xhr.response) {
                const blob = xhr.response;
                const fileName = file.name.replace(/\.pdf$/i, '.tiff');
                
                showMessage('✅ Conversion completed successfully! Download will start automatically.', 'success');
                downloadFile(blob, fileName);
                
                // Reset UI after successful conversion
                setTimeout(() => {
                    resetUploadUI();
                    hideMessage();
                }, 3000);
                
            } else {
                let errorMessage = 'Conversion failed. Please try again.';
                if (xhr.status === 413) {
                    errorMessage = 'File too large. Please select a file under 10MB.';
                } else if (xhr.status === 400) {
                    errorMessage = 'Invalid file format. Please select a valid PDF file.';
                } else if (xhr.status >= 500) {
                    errorMessage = 'Server error. Please try again later.';
                }
                showMessage(errorMessage, 'error');
            }
        };

        // Handle network errors
        xhr.onerror = () => {
            hideProgress();
            convertBtn.disabled = false;
            showMessage('Network error. Please check your connection and try again.', 'error');
        };

        // Handle timeout
        xhr.ontimeout = () => {
            hideProgress();
            convertBtn.disabled = false;
            showMessage('Request timed out. Please try again.', 'error');
        };

        // Set timeout (30 seconds)
        xhr.timeout = 30000;

        // Send request
        xhr.send(formData);
    }

    // PROGRESS UI FUNCTIONS
    function showProgress() {
        progressSection.style.display = "block";
        updateProgress(0);
    }

    function hideProgress() {
        progressSection.style.display = "none";
    }

    function updateProgress(percent) {
        progressBar.style.width = percent + "%";
        progressText.textContent = percent + "%";
    }

    // MESSAGE UI FUNCTIONS
    function showMessage(text, type) {
        messageDiv.textContent = text;
        messageDiv.className = `message ${type} show`;
    }

    function hideMessage() {
        messageDiv.className = "message";
    }

    // DOWNLOAD FUNCTION
    function downloadFile(blob, fileName) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.style.display = "none";
        a.href = url;
        a.download = fileName;
        
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        
        // Clean up the URL object
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    // QUALITY OPTION CHANGE HANDLER
    document.querySelectorAll('input[name="quality"]').forEach(radio => {
        radio.addEventListener('change', () => {
            // Optional: Show different messages based on quality selection
            const quality = radio.value;
            let qualityInfo = '';
            
            switch (quality) {
                case 'high':
                    qualityInfo = 'High quality mode selected. This may take longer to process.';
                    break;
                case 'fast':
                    qualityInfo = 'Fast mode selected. Quick processing with basic quality.';
                    break;
                default:
                    qualityInfo = 'Standard quality selected. Balanced speed and quality.';
            }
            
            // You can show this info if needed
            console.log(qualityInfo);
        });
    });

    // KEYBOARD ACCESSIBILITY
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && e.target === dropzone) {
            fileInput.click();
        }
    });

    // PREVENT DEFAULT DRAG BEHAVIORS ON DOCUMENT
    document.addEventListener('dragover', (e) => e.preventDefault());
    document.addEventListener('drop', (e) => e.preventDefault());
});