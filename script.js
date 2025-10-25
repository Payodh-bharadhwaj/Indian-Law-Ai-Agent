// Wait for the DOM to be fully loaded before running scripts
document.addEventListener('DOMContentLoaded', function () {
    // --- Dark Mode Functionality ---
    const darkModeToggleNav = document.getElementById("darkModeToggleNav");
    const htmlElement = document.documentElement;
    let navToggleIcon = darkModeToggleNav ? darkModeToggleNav.querySelector("i") : null;

    function setTheme(isDark) {
        if (isDark) {
            htmlElement.classList.add("dark");
            if (navToggleIcon) {
                navToggleIcon.classList.remove("fa-moon");
                navToggleIcon.classList.add("fa-sun");
            }
            localStorage.setItem("darkMode", "enabled");
        } else {
            htmlElement.classList.remove("dark");
            if (navToggleIcon) {
                navToggleIcon.classList.remove("fa-sun");
                navToggleIcon.classList.add("fa-moon");
            }
            localStorage.setItem("darkMode", "disabled");
        }
    }

    function initializeThemeIcon() {
        if (!navToggleIcon) return; // Guard clause
        // Current theme is already set by the inline script in <head>
        // We just need to set the icon based on that
        if (htmlElement.classList.contains("dark")) {
            navToggleIcon.classList.remove("fa-moon");
            navToggleIcon.classList.add("fa-sun");
        } else {
            navToggleIcon.classList.remove("fa-sun");
            navToggleIcon.classList.add("fa-moon");
        }
    }

    if (darkModeToggleNav) {
        initializeThemeIcon(); // Initialize icon on page load
        darkModeToggleNav.addEventListener("click", () => {
            // Toggle based on current state of htmlElement, not localStorage directly for the toggle action
            setTheme(!htmlElement.classList.contains("dark"));
        });
    } else {
        console.warn("Dark mode toggle button 'darkModeToggleNav' not found.");
    }

    // --- Search History Functionality ---
    // Make setPromptFromHistory globally accessible if called from inline HTML onclick
    // Or, better, attach event listeners dynamically if history items are static
    // For dynamically added history items, event delegation would be best.
    // Assuming static for now or direct call.
    window.setPromptFromHistory = function(query) {
        const promptInput = document.getElementById('promptInput');
        if (promptInput) {
            promptInput.value = query;
            promptInput.focus();
        } else {
            console.error("Prompt input field 'promptInput' not found.");
        }
    }

    // --- API Call for Find Sections ---
    const submitBtn = document.getElementById("submitBtn");
    const apiUrl = document.body.dataset.apiUrlFindSections; // Get API URL from data attribute

    if (!apiUrl) {
        console.error("API URL for find sections is not defined in body's data-api-url-find-sections attribute.");
    }
    
    if (submitBtn && apiUrl) {
        submitBtn.addEventListener("click", async () => {
            const promptInput = document.getElementById("promptInput");
            const prompt = promptInput ? promptInput.value.trim() : "";
            const resultsDiv = document.getElementById("results");
            const loadingDiv = document.getElementById("loading");

            if (!resultsDiv || !loadingDiv) {
                console.error("Critical display elements (resultsDiv or loadingDiv) not found.");
                return;
            }
            if (!promptInput) {
                console.error("Prompt input element 'promptInput' not found.");
                resultsDiv.innerHTML = '<p class="p-4 text-sm rounded-lg bg-red-100 border-red-500 text-red-700 dark:bg-red-900 dark:border-red-700 dark:text-red-200">Error: Prompt input field is missing.</p>';
                return;
            }

            resultsDiv.innerHTML = "";
            if (!prompt) {
                resultsDiv.innerHTML = '<p class="p-4 text-sm rounded-lg bg-red-100 border-red-500 text-red-700 dark:bg-red-900 dark:border-red-700 dark:text-red-200">Please enter a description.</p>';
                return;
            }

            loadingDiv.style.display = "block";

            try {
                const response = await fetch(apiUrl, { // Use the apiUrl variable
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ prompt: prompt, top_k: 5 }),
                });

                loadingDiv.style.display = "none";

                if (response.status === 401) {
                    // Get login URL from data attribute if needed, or hardcode/redirect simply
                    const loginUrl = document.body.dataset.loginUrl || "/login"; 
                    resultsDiv.innerHTML = `<p class="p-4 text-sm rounded-lg bg-red-100 border-red-500 text-red-700 dark:bg-red-900 dark:border-red-700 dark:text-red-200">Your session has expired. Please <a href="${loginUrl}" class="font-bold hover:underline">log in</a> again.</p>`;
                    return;
                }

                const data = await response.json();

                if (!response.ok || data.error) {
                    let errorMessage = data.error || `Error processing your request. Status: ${response.status}`;
                    resultsDiv.innerHTML = `<p class="p-4 text-sm rounded-lg bg-red-100 border-red-500 text-red-700 dark:bg-red-900 dark:border-red-700 dark:text-red-200">${errorMessage}</p>`;
                    console.error("API Error Response:", data);
                    return;
                }

                const sections = data.results;
                if (!sections || sections.length === 0) {
                    resultsDiv.innerHTML = '<p class="text-gray-500 dark:text-gray-400 italic p-4 bg-white dark:bg-slate-800 rounded-lg shadow">No relevant sections found for your query.</p>';
                } else {
                    sections.forEach((sec) => {
                        const sectionElement = document.createElement("div");
                        sectionElement.className = "bg-white dark:bg-slate-800 p-4 mb-4 rounded-lg shadow hover:shadow-md transition-shadow duration-200";
                        
                        const createText = (text) => document.createTextNode(String(text === null || text === undefined ? "" : text)); // Ensure empty string for null/undefined

                        let sectionHeaderText = "";
                        if (sec.act && sec.section_number) {
                            sectionHeaderText = `${sec.act} - Section ${sec.section_number}`;
                        } else if (sec.act) {
                            sectionHeaderText = sec.act;
                        } else if (sec.section_number) {
                            sectionHeaderText = `Section ${sec.section_number}`;
                        } else {
                            sectionHeaderText = "Legal Provision";
                        }
                        const h3 = document.createElement("h3");
                        h3.className = "text-lg font-semibold text-blue-600 dark:text-blue-400 mb-1";
                        h3.appendChild(createText(sectionHeaderText));
                        sectionElement.appendChild(h3);

                        if (sec.section_title) {
                            const titleP = document.createElement("p");
                            titleP.className = "text-md font-medium text-gray-700 dark:text-gray-300 mb-2";
                            const titleStrong = document.createElement("strong");
                            titleStrong.appendChild(createText("Title: "));
                            titleP.appendChild(titleStrong);
                            titleP.appendChild(createText(sec.section_title));
                            sectionElement.appendChild(titleP);
                        }

                        if (sec.section_text_preview) {
                            const previewP = document.createElement("p");
                            previewP.className = "text-sm text-gray-600 dark:text-gray-400 leading-relaxed mb-2";
                            const previewStrong = document.createElement("strong");
                            previewStrong.appendChild(createText("Preview: "));
                            previewP.appendChild(previewStrong);
                            previewP.appendChild(createText(sec.section_text_preview));
                            sectionElement.appendChild(previewP);
                        } else {
                            const noPreviewP = document.createElement("p");
                            noPreviewP.className = "text-sm text-gray-500 dark:text-gray-400 italic mb-2";
                            noPreviewP.appendChild(createText("No text preview available."));
                            sectionElement.appendChild(noPreviewP);
                        }
                        
                        if (typeof sec.similarity_score === 'number') {
                            const scoreP = document.createElement("p");
                            scoreP.className = "text-xs font-semibold text-green-600 dark:text-green-400";
                            scoreP.appendChild(createText(`Similarity: ${sec.similarity_score.toFixed(4)}`));
                            sectionElement.appendChild(scoreP);
                        }
                        resultsDiv.appendChild(sectionElement);
                    });
                }
            } catch (error) {
                loadingDiv.style.display = "none";
                resultsDiv.innerHTML = `<p class="p-4 text-sm rounded-lg bg-red-100 border-red-500 text-red-700 dark:bg-red-900 dark:border-red-700 dark:text-red-200">An unexpected client-side error occurred: ${error.message}. Check browser console.</p>`;
                console.error("Fetch/Client-side error:", error);
            }
        });
    } else {
        if (!submitBtn) console.error("Submit button ('submitBtn') was not found.");
        if (!apiUrl) console.error("API URL for submit button not found or not defined.");
    }
});