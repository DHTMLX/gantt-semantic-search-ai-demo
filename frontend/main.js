window.addEventListener("DOMContentLoaded", () => {

    let searchResults = null; 
    let matchedIds = new Set();
    let scoreMap = new Map(); 

    function isSearchActive() { return searchResults !== null; }
    function isMatchedId(id) { return matchedIds.has(id); }

    async function search() {
        const input = document.getElementById("search_input");
        const query = input.value.trim();
        if (!query) {
            flush();
            return;
        }

        const status = document.getElementById("toolbar_status");
        const searchBtn = document.getElementById("search_button");
        searchBtn.disabled = true;
        status.textContent = "Searching...";
        status.className = "loading";

        try {
            const response = await fetch("/search", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ query: query })
            });

            if (response.ok) {
                searchResults = await response.json();
                matchedIds = new Set(searchResults.map(record => record.id));
                scoreMap = new Map(searchResults.map(record => [record.id, record.score]));
    
                matchedIds.forEach(id => {
                    gantt.eachParent((parent) => parent.$open = true, id);
                });

                gantt.render();

                if (searchResults.length > 0) {
                    gantt.showTask(searchResults[0].id);
                }
    
                const count = searchResults.length;
                status.textContent = count
                    ? `${count} result${count === 1 ? "" : "s"} found`
                    : "No results";
                status.className = "";
    
                document.getElementById("clear_button").style.display = "";
            } else {
                const message = "Search failed.";
                console.error(message);
                gantt.message({ type: "error", text: message });
                status.textContent = message;
                status.className = "";
            }          
        } catch (error) {
            const message = error.message || "Search failed.";
            console.error(message);
            gantt.message({ type: "error", text: message });
            status.textContent = "Search failed.";
            status.className = "";
        } finally {
            searchBtn.disabled = false;
        }
    }

    function flush() {
        searchResults = null;
        matchedIds.clear();
        scoreMap.clear();
        gantt.render();
        document.getElementById("toolbar_status").textContent = "";
        document.getElementById("toolbar_status").className = "";
        document.getElementById("clear_button").style.display = "none";
    }

    const searchInput = document.getElementById("search_input");
    const searchButton = document.getElementById("search_button");
    const clearButton = document.getElementById("clear_button");

    searchButton.addEventListener("click", () => { search() });
    clearButton.addEventListener("click", () => { flush() });
    searchInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter") search();
        if (e.key === "Escape") flush();
    });

    gantt.plugins({
        tooltip: true,
    });

    gantt.setSkin("dark");

    gantt.templates.grid_row_class = function (start, end, task) {
        if (!isSearchActive()) return "casual";
        return isMatchedId(task.id) ? "highlight" : "dimmed";
    };

    gantt.templates.task_row_class = function (start, end, task) {
        if (!isSearchActive()) return "casual";
        return isMatchedId(task.id) ? "highlight" : "dimmed";
    };

    gantt.templates.task_class = function (start, end, task) {
        if (!isSearchActive()) return "casual_task";
        return isMatchedId(task.id) ? "highlight_task" : "dimmed_task";
    };

    gantt.templates.link_class = function (link) {
        if (!isSearchActive()) return "casual_link";
        return "dimmed_link"
    };

    gantt.config.lightbox.sections = [
        { name: "title", type: "textarea", map_to: "text", focus: true, height: 40 },
        { name: "description", type: "textarea", map_to: "description", height: 70 },
        { name: "time", type: "duration", map_to: "auto" }
    ];

    gantt.config.lightbox.project_sections = [
        { name: "title", type: "textarea", map_to: "text", focus: true, height: 40 },
        { name: "description", type: "textarea", map_to: "description", height: 70 },
        { name: "time", type: "duration", map_to: "auto" }
    ];

    gantt.config.lightbox.milestone_sections = [
        { name: "title", type: "textarea", map_to: "text", focus: true, height: 40 },
        { name: "description", type: "textarea", map_to: "description", height: 70 },
        { name: "time", type: "duration", map_to: "auto" }
    ];

    function getColumns() {
        const columns = [{ name: "text", label: "Task name", resize: true, width: 300, tree: true, align: "left" }];

        if (document.body.offsetWidth >= 1080) {
            columns.push({ name: "start_date", label: "Start time", resize: true, width: 130, align: "center" })
            columns.push({ name: "duration", label: "Duration", resize: true, width: 100, align: "center" })
        }

        if (isSearchActive()) {
            columns.push({
                name: "relevance", 
                label: "Relevance", 
                resize: true, 
                width: 130,
                align: "center",
                template: function (task) {        
                    const score = scoreMap.get(task.id);
                    if (score === undefined) return "";
                    const percentage = Math.round(score * 100);

                    return `
                        <div class="relevance_bar_wrap">
                            <div class="relevance_bar_fill" style="width:${percentage}%"></div>
                        </div>
                        <span class="relevance_label">${percentage}%</span>
                    `;
                }
            })
        }

        columns.push({ name: "add", label: "", width: 40 });

        return columns
    }

    gantt.config.columns = [...getColumns()];
    gantt.attachEvent("onBeforeGanttRender", () => {
        gantt.config.columns = [...getColumns()];
    });

    gantt.init("gantt");

    const dataprocessor = gantt.createDataProcessor((entity, action, data, id) => {
        if (entity != "task" && entity != "link") {
            return Promise.resolve({});
        }
        const urlMap = {
            create: "/api/" + entity + "s/create",
            update: "/api/" + entity + "s/update",
            delete: "/api/" + entity + "s/delete"
        };
        const url = urlMap[action];

        if (!url) {
            return Promise.resolve({});
        }

        return gantt.ajax.post({
            headers: {"Content-Type": "application/json"},
            url: url,
            data: JSON.stringify(data)
        }).catch((error) => {
            const message = error.message || `Failed to execute ${action}`;
            console.error(message);
            gantt.message({ type: "error", text: message });
            throw error;
        });
    });

    try {
        gantt.load("/api/read");
    } catch (error) {
        const status = document.getElementById("toolbar_status");
        const message = error.message || "Failed to initialize data.";
        status.textContent = message;
        status.className = "";
        console.error(message);
        gantt.message({ type: "error", text: message });
    }    

});
