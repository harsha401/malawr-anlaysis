document.addEventListener('DOMContentLoaded', () => {

    // ═══ NAVIGATION ═══
    const navItems = document.querySelectorAll('.nav-item');
    const views    = document.querySelectorAll('.view');

    navItems.forEach(item => {
        item.addEventListener('click', e => {
            e.preventDefault();
            const target = item.dataset.target;
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');
            views.forEach(v => v.id === target ? v.classList.add('active') : v.classList.remove('active'));
            if (target === 'dashboard') loadDashboard();
            if (target === 'history')   loadHistory();
        });
    });

    // ═══ SAMPLE MODAL ═══
    const dropZone       = document.getElementById('drop-zone');
    const fileInput      = document.getElementById('file-input');
    const sampleModal    = document.getElementById('sample-modal');
    const btnCloseModal  = document.getElementById('btn-close-modal');
    const btnManualUpload= document.getElementById('btn-manual-upload');
    const sampleGrid     = document.getElementById('sample-grid');
    const sampleSearch   = document.getElementById('sample-search');
    const sampleFilter   = document.getElementById('sample-type-filter');

    let allSamples = [];

    dropZone.addEventListener('click', () => { sampleModal.classList.remove('hidden'); loadSampleGallery(); });
    btnCloseModal.addEventListener('click', () => sampleModal.classList.add('hidden'));
    btnManualUpload.addEventListener('click', () => { sampleModal.classList.add('hidden'); fileInput.click(); });

    // Allow drag-drop directly onto the page
    dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
    dropZone.addEventListener('drop', e => {
        e.preventDefault(); dropZone.classList.remove('dragover');
        if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
    });
    fileInput.addEventListener('change', () => { if (fileInput.files.length) handleFileUpload(fileInput.files[0]); });

    // ─── Sample Gallery ───
    function loadSampleGallery() {
        if (allSamples.length === 0) {
            sampleGrid.innerHTML = '<div class="spinner"></div>';
            fetch('/api/list_samples').then(r => r.json()).then(data => {
                allSamples = data;
                renderSamples(allSamples);
            }).catch(e => { sampleGrid.innerHTML = '<p style="color:var(--accent-red)">Failed to load samples.</p>'; });
        } else {
            renderSamples(applyFilters());
        }
    }

    function applyFilters() {
        const q    = sampleSearch.value.toLowerCase();
        const type = sampleFilter.value;
        return allSamples.filter(s => s.filename.toLowerCase().includes(q) && (type === 'all' || s.type === type));
    }

    function renderSamples(samples) {
        sampleGrid.innerHTML = '';
        if (!samples.length) {
            sampleGrid.innerHTML = '<p style="color:var(--text-secondary);grid-column:1/-1">No samples match filters.</p>';
            return;
        }
        samples.forEach(s => {
            const sizeKB = (s.size / 1024).toFixed(1);
            const card = document.createElement('div');
            card.className = 'sample-card';
            card.innerHTML = `
                <div class="thumb"><img src="${s.thumbnail}" alt="preview"></div>
                <div class="filename">${s.filename}</div>
                <div class="meta"><span>${s.type}</span><span>${sizeKB} KB</span></div>
            `;
            card.addEventListener('click', () => { sampleModal.classList.add('hidden'); loadSelectedSample(s.filename); });
            sampleGrid.appendChild(card);
        });
    }

    sampleSearch.addEventListener('input', () => renderSamples(applyFilters()));
    sampleFilter.addEventListener('change', () => renderSamples(applyFilters()));

    // ═══ FILE HANDLING ═══
    function showLoading(msg = 'Running AI Pipeline...') {
        document.getElementById('loading-text').innerText = msg;
        dropZone.classList.add('hidden');
        document.getElementById('loading-overlay').classList.remove('hidden');
        document.getElementById('verdict-panel').classList.add('hidden');
        document.getElementById('results-meta').classList.add('hidden');
        document.getElementById('explain-panel').classList.add('hidden');
        document.getElementById('results-visuals').classList.add('hidden');
    }
    function hideLoading() {
        dropZone.classList.remove('hidden');
        document.getElementById('loading-overlay').classList.add('hidden');
    }

    function handleFileUpload(file) {
        showLoading('Analyzing binary file...');
        const fd = new FormData();
        fd.append('file', file);
        fetch('/api/upload', { method: 'POST', body: fd })
            .then(r => r.json()).then(data => { hideLoading(); if (data.error) { alert(data.error); return; } displayResults(data); })
            .catch(() => { hideLoading(); alert('Connection error.'); });
    }

    function loadSelectedSample(filename) {
        showLoading(`Loading ${filename}...`);
        fetch('/api/load_sample', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename })
        }).then(r => r.json()).then(data => { hideLoading(); if (data.error) { alert(data.error); return; } displayResults(data); })
          .catch(() => { hideLoading(); alert('Connection error.'); });
    }

    // ═══ DISPLAY RESULTS ═══
    let currentScanId   = null;
    let smoothHeatmap   = '';
    let preciseHeatmap  = '';

    function displayResults(data) {
        currentScanId  = data.id;
        smoothHeatmap  = data.images.heatmap_smooth;
        preciseHeatmap = data.images.heatmap_precise;

        // ─── Show panels ───
        document.getElementById('verdict-panel').classList.remove('hidden');
        document.getElementById('results-meta').classList.remove('hidden');
        document.getElementById('explain-panel').classList.remove('hidden');
        document.getElementById('results-visuals').classList.remove('hidden');

        // ─── Risk Gauge ───
        animateGauge(data.threat_score, data.risk_level);

        // ─── Verdict ───
        const verdictEl = document.getElementById('verdict-text');
        verdictEl.innerText = data.verdict;
        verdictEl.className = 'verdict-text ' + (data.verdict === 'Likely Malware' ? 'malware' : 'benign');

        const badge = document.getElementById('severity-badge');
        badge.innerText = data.risk_level + ' RISK';
        badge.className = 'badge ' + data.risk_level.toLowerCase();

        const cacheTag = document.getElementById('cache-tag');
        data.from_cache ? cacheTag.classList.remove('hidden') : cacheTag.classList.add('hidden');

        // ─── Metadata ───
        document.getElementById('pred-hash').innerText    = data.md5;
        document.getElementById('pred-size').innerText    = data.size.toLocaleString() + ' bytes';
        document.getElementById('pred-entropy').innerText = data.entropy + ' bits';
        document.getElementById('pred-gap').innerText     = data.certainty_gap + '%';

        // ─── Top 3 ───
        const t3 = document.getElementById('pred-top3');
        t3.innerHTML = '';
        data.top3.forEach(p => {
            t3.innerHTML += `
                <div class="pred-row"><span>${p.family}</span><span>${p.confidence}%</span></div>
                <div class="pred-bar"><div class="pred-fill" style="width:${p.confidence}%"></div></div>
            `;
        });

        // ─── Confidence Interpretation ───
        document.getElementById('conf-interp-box').innerHTML =
            `<strong>${data.confidence_label}</strong><br>${data.confidence_detail}`;

        // ─── AI Explanation ───
        document.getElementById('explain-text').innerText = data.explanation;

        // ─── Images (fade-in transitions) ───
        const fadeIn = (id, src) => {
            const el = document.getElementById(id);
            el.style.opacity = '0';
            el.style.transition = 'opacity 0.5s ease';
            el.onload = () => { el.style.opacity = '1'; };
            el.src = src;
        };
        fadeIn('img-grayscale',        data.images.grayscale);
        fadeIn('img-heatmap-base',     data.images.grayscale);
        fadeIn('img-heatmap-overlay',  smoothHeatmap);
        fadeIn('img-entropy-hm',       data.images.entropy_heatmap);
        fadeIn('img-histogram',        data.images.histogram);
        document.getElementById('img-heatmap-overlay').style.opacity = '0.75';

        // Reset toggle to smooth
        document.getElementById('heatmap-toggle').checked = false;

        // ─── Behaviors ───
        const bl = document.getElementById('behavior-list');
        bl.innerHTML = data.behaviors.map(b => `<li>${b}</li>`).join('');
    }

    // ═══ GAUGE ANIMATION ═══
    function animateGauge(score, riskLevel) {
        const arc = document.getElementById('gauge-arc');
        const txt = document.getElementById('gauge-score-text');
        const totalDash = 283;
        const offset    = totalDash - (score / 100) * totalDash;
        const color = riskLevel === 'High' ? '#f43f5e' : riskLevel === 'Medium' ? '#f59e0b' : '#10b981';

        arc.style.strokeDashoffset = offset;
        arc.style.stroke = color;
        txt.style.fill = color;

        // Animate number
        let current = 0;
        const step = score / 40;
        const timer = setInterval(() => {
            current = Math.min(current + step, score);
            txt.textContent = Math.round(current);
            if (current >= score) clearInterval(timer);
        }, 25);
    }

    // ═══ HEATMAP TOGGLE ═══
    const heatmapToggle  = document.getElementById('heatmap-toggle');
    const heatmapOverlay = document.getElementById('img-heatmap-overlay');
    heatmapToggle.addEventListener('change', () => {
        heatmapOverlay.src = heatmapToggle.checked ? preciseHeatmap : smoothHeatmap;
    });

    // ═══ OPACITY SLIDER ═══
    document.getElementById('opacity-slider').addEventListener('input', e => {
        heatmapOverlay.style.opacity = e.target.value / 100;
    });

    // ═══ PDF EXPORT ═══
    document.getElementById('btn-export').addEventListener('click', () => {
        if (currentScanId) window.open(`/api/export/${currentScanId}`, '_blank');
    });

    // ═══ DASHBOARD ═══
    function loadDashboard() {
        fetch('/api/metrics').then(r => r.json()).then(data => {
            document.getElementById('stat-scanned').innerText = data.total_scanned.toLocaleString();
            document.getElementById('stat-threats').innerText  = data.threats_detected.toLocaleString();

            const ctx    = document.getElementById('pieChart').getContext('2d');
            const labels = Object.keys(data.families);
            const values = Object.values(data.families);
            if (window.distChart) window.distChart.destroy();
            window.distChart = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: labels.length ? labels : ['No Data'],
                    datasets: [{ data: values.length ? values : [1], backgroundColor: ['#f43f5e','#f59e0b','#10b981','#0ea5e9','#8b5cf6','#ec4899'], borderWidth: 0 }]
                },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#f8fafc', font: { size: 12 } } } } }
            });
        });
    }

    // ═══ HISTORY ═══
    function loadHistory() {
        fetch('/api/history').then(r => r.json()).then(data => {
            const tbody = document.getElementById('history-body');
            tbody.innerHTML = '';
            if (!data.length) { tbody.innerHTML = '<tr><td colspan="5" style="color:var(--text-secondary);padding:1rem">No scans recorded yet.</td></tr>'; return; }
            data.forEach(row => {
                const riskClass = row.threat_score > 70 ? 'high' : row.threat_score > 30 ? 'medium' : 'low';
                tbody.innerHTML += `
                    <tr>
                        <td style="color:var(--text-secondary)">${new Date(row.timestamp).toLocaleString()}</td>
                        <td><span style="font-family:monospace;color:var(--accent-blue)">${row.filename}</span></td>
                        <td>${row.top_prediction}</td>
                        <td>${row.confidence}%</td>
                        <td><span class="badge ${riskClass}">${row.threat_score}/100</span></td>
                    </tr>`;
            });
        });
    }

    // ═══ PRESENTATION MODE ═══
    const btnPmode = document.getElementById('btn-pmode');
    let pmodeOn = false;
    if (btnPmode) {
        btnPmode.addEventListener('click', () => {
            pmodeOn = !pmodeOn;
            document.body.classList.toggle('pmode', pmodeOn);
            btnPmode.innerHTML = pmodeOn
                ? '<i class="ph ph-x-circle"></i> Exit Presentation'
                : '<i class="ph ph-presentation-chart"></i> Presentation Mode';
        });
    }

    // ═══ IMAGE FADE-IN TRANSITIONS ═══
    function fadeInImage(imgEl, src) {
        imgEl.style.opacity = '0';
        imgEl.style.transition = 'opacity 0.5s ease';
        imgEl.onload = () => { imgEl.style.opacity = '1'; };
        imgEl.src = src;
    }

    // Patch displayResults to use fadeInImage
    const _origDisplayResults = displayResults;
    window._fadeImages = function(data) {
        fadeInImage(document.getElementById('img-grayscale'),     data.images.grayscale);
        fadeInImage(document.getElementById('img-heatmap-base'),  data.images.grayscale);
        fadeInImage(document.getElementById('img-heatmap-overlay'), data.images.heatmap_smooth);
        fadeInImage(document.getElementById('img-entropy-hm'),    data.images.entropy_heatmap);
        fadeInImage(document.getElementById('img-histogram'),     data.images.histogram);
    };
});
