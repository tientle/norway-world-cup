(() => {
  const $ = (selector) => document.querySelector(selector);
  const pct = (value) => `${Math.round(value * 100)}%`;
  const state = { opponent: 'Brazil', friendlyWeight: 1, halfLife: 730 };
  const progress = $('#reading-progress');
  let scheduled = false;
  const updateProgress = () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    progress.style.width = `${max > 0 ? Math.max(0, Math.min(100, scrollY / max * 100)) : 0}%`;
    scheduled = false;
  };
  addEventListener('scroll', () => { if (!scheduled) { scheduled = true; requestAnimationFrame(updateProgress); } }, { passive: true });
  addEventListener('resize', updateProgress);
  updateProgress();
  $('#ten-matches').innerHTML = Array.from({ length: 10 }, (_, i) => `<i aria-hidden="true" title="Illustrative tile ${i + 1}"></i>`).join('');

  function renderValidation(d) {
    const name = r => r.name === d.selected.name ? 'Selected weighted Poisson' : r.name;
    const cells = (r,n) => `<tr><td>${n}</td><td>${(r.accuracy*100).toFixed(1)}%</td><td>${r.brier.toFixed(3)}</td><td>${r.log_loss.toFixed(3)}</td></tr>`;
    $('#comparison-rows').innerHTML=d.comparison.map(r=>cells(r,name(r))).join('');
    $('#validation-rows').innerHTML=d.validation.map(r=>cells(r,r.config.name)).join('');
    $('#comparison-bars').innerHTML=d.comparison.map(r=>`<div class="validation-bar"><span>${name(r)}</span><strong>${(r.accuracy*100).toFixed(1)}%</strong><div><i style="width:${r.accuracy*100}%"></i></div></div>`).join('');
    $('#validation-summary').textContent=`The selected model achieved ${(d.test.accuracy*100).toFixed(1)}% accuracy and ${((1-d.test.log_loss/d.comparison[0].log_loss)*100).toFixed(1)}% lower log loss than the historical-frequency baseline.`;
    function calibration(){const rows=d.calibration.filter(r=>r.outcome===$('#calibration-outcome').value);const x=v=>50+360*v,y=v=>390-360*v;let s='<svg viewBox="0 0 450 445" role="img" aria-label="Calibration plot">';for(let i=0;i<=5;i++){let v=i/5;s+=`<path d="M50 ${y(v)} H410 M${x(v)} 30 V390" stroke="#e1e5ea"/><text x="42" y="${y(v)+4}" text-anchor="end" font-size="12">${i*20}%</text><text x="${x(v)}" y="410" text-anchor="middle" font-size="12">${i*20}%</text>`;}s+='<path d="M50 390 L410 30" stroke="#68778a" stroke-dasharray="5 5"/><text x="230" y="435" text-anchor="middle" font-size="13">Predicted probability</text><text transform="translate(12 210) rotate(-90)" text-anchor="middle" font-size="13">Observed frequency</text>';for(const r of rows)s+=`<circle cx="${x(r.predicted)}" cy="${y(r.observed)}" r="${3+Math.sqrt(r.n)/2}" fill="#a92e43" opacity=".8"><title>${pct(r.predicted)} predicted, ${pct(r.observed)} observed, n=${r.n}</title></circle>`;$('#calibration-chart').innerHTML=s+'</svg>';}
    $('#calibration-outcome').addEventListener('change',calibration);calibration();
  }
  fetch('data.json').then(response => {
    if (!response.ok) throw new Error(`Data unavailable (${response.status})`);
    return response.json();
  }).then(data => {
    const base = data.scenarios.find(s => s.halfLife === state.halfLife && s.friendlyWeight === state.friendlyWeight);
    if (!base) throw new Error('Default scenario is missing');
    $('#qualifying-list').innerHTML = data.qualifiers.map(g =>
      `<div class="qual-row"><span>${g.date.replace(', 2025', '')}</span><span>${g.opponent}</span><b>${g.for}–${g.against}</b></div>`).join('');
    $('#result-list').innerHTML = data.results.map(g => {
      const chance = base.games[g.opponent]?.['Norway win'];
      const win = g.for > g.against;
      return `<div class="result-row"><span class="date">${g.date}</span><span class="opp">${g.opponent}</span><span class="score ${win ? 'win' : ''}">${g.for}–${g.against}</span><div class="result-meter" aria-label="Pre-tournament Norway win probability ${pct(chance)} against ${g.opponent}"><span class="track"><i style="width:${chance * 100}%"></i></span><b>${pct(chance)}</b></div></div>`;
    }).join('');

    function render() {
      const scenario = data.scenarios.find(s => s.halfLife === state.halfLife && s.friendlyWeight === state.friendlyWeight);
      const game = scenario.games[state.opponent];
      const win = game['Norway win'], draw = game.Draw, loss = game['Opponent win'];
      $('#card-opponent').textContent = state.opponent.toUpperCase();
      $('#loss-team').textContent = state.opponent.toUpperCase();
      $('#norway-prob').textContent = pct(win);
      $('#win-label').textContent = pct(win);
      $('#draw-label').textContent = pct(draw);
      $('#loss-label').textContent = pct(loss);
      $('#norway-xg').textContent = game['Norway xGoals*'].toFixed(2);
      $('#opponent-xg').textContent = game['Opponent xGoals*'].toFixed(2);
      const bar = $('#outcome-bar');
      bar.replaceChildren(...[['win',win],['tie',draw],['lose',loss]].map(([name,value]) => {
        const segment = document.createElement('div'); segment.className = name; segment.style.width = `${value * 100}%`; return segment;
      }));
      bar.setAttribute('aria-label', `Norway ${pct(win)}, draw ${pct(draw)}, ${state.opponent} ${pct(loss)}`);
      $('#value-rows').innerHTML = data.marketOdds.map(q => {
        const p = base.games[q.opponent]['Norway win'], be = 1/q.decimal, edge = p-be;
        return `<tr><td>${q.opponent}</td><td><a href="${q.url}">+${q.american}</a><small> · ${q.quoteDate}</small></td><td>${pct(be)}</td><td>${pct(p)}</td><td>${edge>=0?'+':'−'}${(Math.abs(edge)*100).toFixed(1)} pp</td></tr>`;
      }).join('');
      const range = data.scenarios.map(s => s.games[state.opponent]['Norway win']);
      const lo = Math.min(...range), hi = Math.max(...range);
      $('#change-note').textContent = `Across the nine displayed settings, Norway’s one-match chance against ${state.opponent} ranges from ${pct(lo)} to ${pct(hi)}. The current setting gives ${pct(win)}. This range describes sensitivity to the model settings.`;
    }
    $('#opponent').addEventListener('change', event => { state.opponent = event.target.value; render(); });
    function bindButtons(container, attribute, key, convert) {
      $(container).addEventListener('click', event => {
        const button = event.target.closest(`button[${attribute}]`);
        if (!button) return;
        state[key] = convert(button.getAttribute(attribute));
        $(container).querySelectorAll('button').forEach(b => {
          const selected = b === button;
          b.classList.toggle('selected', selected);
          b.setAttribute('aria-pressed', String(selected));
        });
        render();
      });
    }
    bindButtons('#friendly-controls', 'data-weight', 'friendlyWeight', Number);
    bindButtons('#age-controls', 'data-half', 'halfLife', Number);
    document.querySelectorAll('#friendly-controls button, #age-controls button').forEach(b=>{const active=b.hasAttribute('data-weight')?Number(b.dataset.weight)===state.friendlyWeight:Number(b.dataset.half)===state.halfLife;b.classList.toggle('selected',active);b.setAttribute('aria-pressed',String(active));});
    renderValidation(data);
    render();
  }).catch(error => {
    console.error(error);
    $('#qualifying-list').textContent = 'The match data could not load. Serve this folder with a local web server or open it on GitHub Pages.';
    $('#result-list').textContent = 'The result data could not load.';
    $('#lab').querySelector('.lab-note').textContent = 'The interactive forecast data could not load. Please refresh the page.';
  });
})();
