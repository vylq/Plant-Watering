const moistureEl = document.getElementById('moistureVal');
const pumpEl = document.getElementById('pumpVal');
const pumpSourceEl = document.getElementById('pumpSource');
const connDot = document.getElementById('connDot');
const connText = document.getElementById('connText');
const eventsBody = document.querySelector('#events tbody');

const fmtTime = (ts) => new Date(ts * 1000).toLocaleTimeString();

const ctx = document.getElementById('chart').getContext('2d');
const chart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [
      {
        label: 'Влажность, %',
        data: [],
        borderColor: '#4f8cff',
        backgroundColor: 'rgba(79,140,255,0.15)',
        tension: 0.3,
        pointRadius: 0,
        fill: true,
      },
      {
        label: 'Насос',
        data: [],
        borderColor: '#3ddc84',
        backgroundColor: 'rgba(61,220,132,0.1)',
        stepped: true,
        pointRadius: 0,
        yAxisID: 'y2',
      },
    ],
  },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: { mode: 'index', intersect: false },
    scales: {
      y: { min: 0, max: 100, ticks: { color: '#8a93a6' }, grid: { color: '#262a36' } },
      y2: {
        position: 'right',
        min: 0, max: 1,
        ticks: { stepSize: 1, color: '#8a93a6' },
        grid: { drawOnChartArea: false },
      },
      x: { ticks: { color: '#8a93a6', maxTicksLimit: 8 }, grid: { color: '#262a36' } },
    },
    plugins: { legend: { labels: { color: '#e6e6e6' } } },
  },
});

const MAX_POINTS = 200;

function pushReading(r) {
  if (r.ts == null) return;
  chart.data.labels.push(fmtTime(r.ts));
  chart.data.datasets[0].data.push(r.moisture);
  chart.data.datasets[1].data.push(r.pump ? 1 : 0);
  while (chart.data.labels.length > MAX_POINTS) {
    chart.data.labels.shift();
    chart.data.datasets[0].data.shift();
    chart.data.datasets[1].data.shift();
  }
  chart.update('none');

  moistureEl.textContent = r.moisture;
  pumpEl.textContent = r.pump ? 'ON' : 'OFF';
  pumpEl.className = r.pump ? 'pump-on' : 'pump-off';
  pumpSourceEl.textContent = r.manual ? 'режим: ручной' : 'режим: авто';
}

async function loadHistory() {
  const res = await fetch('/api/history?limit=200');
  const data = await res.json();
  for (const r of data) pushReading(r);
}

async function loadEvents() {
  const res = await fetch('/api/pump-events?limit=30');
  const data = await res.json();
  eventsBody.innerHTML = '';
  for (const e of data) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${fmtTime(e.ts)}</td>
      <td class="${e.action === 'on' ? 'pump-on' : 'pump-off'}">${e.action.toUpperCase()}</td>
      <td>${e.source}</td>`;
    eventsBody.appendChild(tr);
  }
}

function connectWs() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => { connDot.className = 'dot on'; connText.textContent = 'Connected'; };
  ws.onclose = () => {
    connDot.className = 'dot off';
    connText.textContent = 'Disconnected — retrying...';
    setTimeout(connectWs, 1500);
  };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === 'reading') {
      pushReading(msg);
      loadEvents();
    }
  };
}

document.getElementById('btnOn').addEventListener('click', async () => {
  await fetch('/api/pump', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'on' }) });
});
document.getElementById('btnOff').addEventListener('click', async () => {
  await fetch('/api/pump', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'off' }) });
});

(async () => {
  await loadHistory();
  await loadEvents();
  connectWs();
})();
