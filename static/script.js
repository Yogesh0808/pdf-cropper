document.addEventListener("DOMContentLoaded", () => {
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("file-input");
    const convertBtn = document.getElementById("convert-btn");
    const progressSection = document.getElementById("progress-section");
    const progressBar = document.getElementById("progress-bar");
    const progressText = document.getElementById("progress-text");
    const messageDiv = document.getElementById("message");
    
    let selectedFile = null;

    /*function showOverlay(msg) {
    let overlay = document.getElementById('debug-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'debug-overlay';
        overlay.style.cssText = `
            position:fixed;bottom:10px;left:10px;z-index:9999;
            max-width:90%;padding:10px;
            background:#000;color:#0f0;font-family:monospace;
            font-size:14px;white-space:pre-wrap;
            border:2px solid #0f0;border-radius:4px;
        `;
        document.body.appendChild(overlay);
    }
    overlay.textContent += `\n${new Date().toLocaleTimeString()} → ${msg}`;
    }*/

    // ================
    // SOUND UTILITIES
    // ================
    // Preload audio file for instant, reliable playback
    const successAudio = new Audio('/static/audio.mp3');
    successAudio.volume = 0.7;
    successAudio.load(); // Preload the audio

    function playSuccessSound() {
        successAudio.currentTime = 0; // Reset to beginning
        successAudio.play().catch(e => {
            console.warn("Audio playback failed (usually due to browser policy):", e);
        });
    }

    // DRAG & DROP FUNCTIONALITY
    dropzone.addEventListener("click", () => {
        fileInput.value = ''; // Clear previous selection
        fileInput.click();
    });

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
        
        if (!file.name.toLowerCase().endsWith('.pdf')) {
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

        // Focus convert button for keyboard users
        setTimeout(() => convertBtn.focus(), 100);
    }

    // UPDATE UPLOAD UI WHEN FILE SELECTED
    function updateUploadUI(file) {
        // Force re-render by temporarily removing class
        dropzone.classList.remove("file-selected");
        void dropzone.offsetWidth; // Trigger reflow
        dropzone.classList.add("file-selected");
        
        dropzone.innerHTML = `
            <div class="upload-icon">✅</div>
            <h3>Ready to Convert</h3>
            <p><strong>${escapeHtml(file.name)}</strong></p>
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
        fileInput.value = ''; // Clear file input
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

        // Show "Uploading..." state in dropzone
        dropzone.innerHTML = `
            <div class="upload-icon">⏳</div>
            <h3>Uploading...</h3>
            <p>Please wait while we process your file</p>
        `;

        const formData = new FormData();
        formData.append("file", file);

        const xhr = new XMLHttpRequest();
        xhr.open("POST", endpoint, true);
        xhr.setRequestHeader("Accept", "application/json");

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

            try {
                const response = JSON.parse(xhr.responseText);

                if (xhr.status === 200 && response.success) {
                    playSuccessSound(); // 🎵 Play success sound

                    // ✅ IMMEDIATELY update dropzone to show success state
                    if (selectedFile) {
                        updateUploadUI(selectedFile);
                    }

                    showMessage(
                        `✅ ${response.message}`,
                        'success',
                        {
                            path: response.path,
                            filename: response.filename
                        }
                    );
                    
                    // Auto-reset after 3 seconds
                    setTimeout(() => {
                        resetUploadUI();
                    }, 3000);
                    
                } else {
                    let errorMessage = 'Conversion failed. Please try again.';
                    if (xhr.status === 413) {
                        errorMessage = 'File too large. Please select a file under 10MB.';
                    } else if (xhr.status === 400) {
                        errorMessage = 'Invalid file format. Please select a valid PDF file.';
                    } else if (xhr.status >= 500) {
                        errorMessage = 'Server error. Please try again later.';
                    } else if (response.detail) {
                        errorMessage = response.detail;
                    }
                    showMessage(errorMessage, 'error');
                    
                    // ❌ On error, reset UI immediately
                    resetUploadUI();
                }
            } catch (e) {
                showMessage('Unexpected response from server. Please try again.', 'error');
                resetUploadUI(); // ❌ Reset on parse error too
            }
        };

        // Handle network errors
        xhr.onerror = () => {
            hideProgress();
            convertBtn.disabled = false;
            showMessage('Network error. Please check your connection and try again.', 'error');
            resetUploadUI();
        };

        // Handle timeout
        xhr.ontimeout = () => {
            hideProgress();
            convertBtn.disabled = false;
            showMessage('Request timed out. Please try again.', 'error');
            resetUploadUI();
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
    function showMessage(text, type, data = null) {
        // Escape HTML to prevent XSS
        messageDiv.innerHTML = escapeHtml(text);
        
        // Add action buttons if success and data provided
        if (type === 'success' && data && data.path) {
            const actionsDiv = document.createElement('div');
            actionsDiv.className = 'action-buttons';
            
            // Button 1: Copy to Clipboard (Image) — BEST FOR AUTOCAD
            const pasteBtn = document.createElement('button');
            pasteBtn.className = 'action-btn paste';
            pasteBtn.textContent = '📋 Copy Image to Clipboard';
            pasteBtn.onclick = async () => {
                try {
                    const response = await fetch(`file:///${encodeURIComponent(data.path).replace(/%2F/g, '/')}`);
                    const blob = await response.blob();
                    const item = new ClipboardItem({ [blob.type]: blob });
                    
                    await navigator.clipboard.write([item]);
                    pasteBtn.textContent = '✓ Image Copied! Paste into AutoCAD';
                    
                    setTimeout(() => {
                        pasteBtn.textContent = '📋 Copy Image to Clipboard';
                    }, 3000);
                } catch (err) {
                    console.error("Failed to copy image: ", err);
                    pasteBtn.textContent = '❌ Failed. Try “Show in Folder”';
                    // Fallback: copy path
                    navigator.clipboard.writeText(data.path).catch(() => {});
                }
            };
            
            // ✅ Button 2: Reveal File in Explorer (Just like Teams/Outlook)
            const revealBtn = document.createElement('button');
            revealBtn.className = 'action-btn open-folder';
            revealBtn.textContent = '📁 Show in Folder';
            revealBtn.onclick = async () => {
            //showOverlay("CLICKED: preparing request with path = " + data.path);
            //alert("CLICKED! Sending to API:\n" + data.path);

            try {
                const apiUrl = `${window.location.origin}/api/reveal-file/`;
                //showOverlay("POST → " + apiUrl);

                const response = await fetch(apiUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ path: data.path })
                });

                //showOverlay("HTTP status: " + response.status);

                const result = await response.json();
                //showOverlay("Response JSON: " + JSON.stringify(result));

                if (result.success) {
                    revealBtn.textContent = '✅ Revealed!';
                    setTimeout(() => {
                        revealBtn.textContent = '📁 Show in Folder';
                    }, 2000);
                } else {
                    alert("❌ API returned failure:\n" + result.message);
                    throw new Error(result.message);
                }

            } catch (err) {
                //showOverlay("FETCH ERROR: " + err);
                alert("❌ FETCH FAILED\n" + err + "\n\nPath copied to clipboard.");
                navigator.clipboard.writeText(data.path).catch(()=>{});
            }
        };
            
            // Button 3: Copy Path (fallback)
            const copyBtn = document.createElement('button');
            copyBtn.className = 'action-btn copy-path';
            copyBtn.textContent = '🔗 Copy File Path';
            copyBtn.onclick = () => {
                navigator.clipboard.writeText(data.path)
                    .then(() => {
                        copyBtn.textContent = '✓ Copied!';
                        setTimeout(() => {
                            copyBtn.textContent = '🔗 Copy File Path';
                        }, 2000);
                    })
                    .catch(err => {
                        alert('Failed to copy: ' + err);
                    });
            };
            
            actionsDiv.appendChild(pasteBtn);
            actionsDiv.appendChild(revealBtn);  // ✅ This is the good one!
            actionsDiv.appendChild(copyBtn);
            messageDiv.appendChild(actionsDiv);
        }
        
        messageDiv.className = `message ${type} show`;
    }

    function hideMessage() {
        messageDiv.innerHTML = '';
        messageDiv.className = "message";
    }

    // Escape HTML to prevent XSS
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // QUALITY OPTION CHANGE HANDLER
    document.querySelectorAll('input[name="quality"]').forEach(radio => {
        radio.addEventListener('change', () => {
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
