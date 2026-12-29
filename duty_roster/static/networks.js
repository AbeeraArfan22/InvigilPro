document.addEventListener("DOMContentLoaded", function () {
    const ns = "http://www.w3.org/2000/svg";
    function svgNode(tag, attrs, text) {
        const node = document.createElementNS(ns, tag);
        Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
        if (text !== undefined) node.textContent = text;
        return node;
    }
    document.querySelectorAll(".network-panel").forEach(function (panel) {
        const svg = panel.querySelector(".network-svg");
        const date = panel.querySelector(".network-date");
        const detail = panel.querySelector(".network-detail");
        const bipartite = panel.dataset.kind === "teacher-slot";
        let graph = null, selected = null, requestId = 0;

        function draw() {
            svg.replaceChildren();
            if (!graph) return;
            const positions = new Map();
            const byId = new Map(graph.nodes.map(n => [n.id, n]));
            const neighbors = new Set();
            graph.edges.forEach(e => {
                if (e.source === selected) neighbors.add(e.target);
                if (e.target === selected) neighbors.add(e.source);
            });
            let width = 900, height;
            if (bipartite) {
                const teachers = graph.nodes.filter(n => n.type === "teacher");
                const slots = graph.nodes.filter(n => n.type === "slot");
                height = Math.max(260, 70 + 30 * Math.max(teachers.length, slots.length));
                teachers.forEach((n, i) => positions.set(n.id, [335, 58 + i * 30]));
                slots.forEach((n, i) => positions.set(n.id, [560, 58 + i * 30]));
                svg.appendChild(svgNode("text", {x: 320, y: 24, "text-anchor": "end", "font-weight": 700}, "Teachers"));
                svg.appendChild(svgNode("text", {x: 575, y: 24, "font-weight": 700}, "Exam slots"));
            } else {
                height = 600;
                const count = graph.nodes.length;
                graph.nodes.forEach((n, i) => {
                    const angle = 2 * Math.PI * i / Math.max(1, count) - Math.PI / 2;
                    positions.set(n.id, count === 1 ? [450, 300] :
                        [450 + 235 * Math.cos(angle), 300 + 235 * Math.sin(angle)]);
                });
            }
            svg.setAttribute("viewBox", "0 0 " + width + " " + height);
            svg.setAttribute("height", height);
            svg.setAttribute("role", "group");
            if (!graph.nodes.length) {
                svg.appendChild(svgNode("text", {x: 450, y: 120, "text-anchor": "middle"}, "No teachers assigned for this date."));
            }
            graph.edges.forEach(e => {
                const a = positions.get(e.source), b = positions.get(e.target);
                if (!a || !b) return;
                const active = selected === e.source || selected === e.target;
                svg.appendChild(svgNode("line", {
                    x1: a[0], y1: a[1], x2: b[0], y2: b[1],
                    stroke: active ? "#16816c" : "#7795ab",
                    "stroke-width": active ? 2.8 : Math.min(4, 1 + Math.log2(e.weight + 1) * .65),
                    opacity: selected ? (active ? .95 : .08) : (bipartite ? .23 : .38)
                }));
            });
            graph.nodes.forEach(n => {
                const [x, y] = positions.get(n.id);
                const active = selected === n.id;
                const group = svgNode("g", {class: "network-node", tabindex: 0, role: "button",
                    "aria-label": n.label, "aria-pressed": active ? "true" : "false",
                    opacity: !selected || active || neighbors.has(n.id) ? 1 : .35});
                group.appendChild(svgNode("title", {}, n.label + (n.role ? " · " + n.role : "")));
                group.appendChild(svgNode("circle", {cx: x, cy: y, r: active ? 12 : (bipartite ? 7 : 11),
                    fill: n.type === "slot" ? "#16816c" : "#397cb8",
                    stroke: active ? "#16816c" : "#ffffff", "stroke-width": active ? 4 : 1.5}));
                if (bipartite) {
                    const teacher = n.type === "teacher";
                    const label = n.label.length > 43 ? n.label.slice(0, 41) + "…" : n.label;
                    group.appendChild(svgNode("text", {x: x + (teacher ? -14 : 14), y: y + 4,
                        "text-anchor": teacher ? "end" : "start", "font-size": 13}, label));
                } else {
                    const initials = n.label.replace(/^(Mr\.|Ms\.|Mrs\.|Dr\.|Syeda)\s*/i, "")
                        .split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0]).join("");
                    group.appendChild(svgNode("text", {x, y: y + 3.5, "text-anchor": "middle",
                        "font-size": 9, "font-weight": 700, style: "fill:white;pointer-events:none"}, initials));
                }
                function selectNode() {
                    selected = selected === n.id ? null : n.id;
                    draw();
                    const groups = svg.querySelectorAll(".network-node");
                    const index = graph.nodes.findIndex(item => item.id === n.id);
                    if (groups[index]) groups[index].focus();
                }
                group.addEventListener("click", selectNode);
                group.addEventListener("keydown", e => {
                    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectNode(); }
                });
                svg.appendChild(group);
            });
            if (selected && byId.has(selected)) {
                const n = byId.get(selected);
                const links = Array.from(neighbors).map(id => byId.get(id).label);
                detail.textContent = n.label + (n.role ? " · " + n.role : "") + " — " +
                    links.length + " connection(s)" + (links.length ? ": " + links.join("; ") : ".");
            } else {
                detail.textContent = "Select a node to highlight its connections.";
            }
        }
        async function load() {
            const id = ++requestId;
            selected = null;
            graph = null;
            svg.replaceChildren();
            detail.textContent = "Loading graph…";
            try {
                const response = await fetch(panel.dataset.url + "?" + new URLSearchParams({date: date.value}));
                if (!response.ok) throw new Error("Graph unavailable");
                const data = await response.json();
                if (id !== requestId) return;
                graph = data;
                draw();
            } catch (error) {
                if (id === requestId) detail.textContent = "Unable to load the graph. Change the date to retry.";
            }
        }
        date.addEventListener("change", load);
        panel.querySelector(".network-reset").addEventListener("click", function () { selected = null; draw(); });
        load();
    });
});
