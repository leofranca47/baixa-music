# Evidence — Estado pré-remoção (T01)

Data: 2026-12-29
Feature: remover-google-adsense

## 1. Snapshot do `<body>...</html>` de `app/static/index.html` (UI-01)

Capturado antes de qualquer edição via `html[html.index("<body"):]`.
Bytes: 15690 — SHA-256: `e65edb0388aca2e450d2b0186d0adcca7de509754d3198e666c13e46ad6c884f`

```html
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col items-center justify-center p-4 selection:bg-rose-500 selection:text-white">
  <div class="w-full max-w-xl">
    
    <!-- Header -->
    <div class="text-center mb-8">
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold uppercase tracking-wider mb-3">
        <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 24 24">
          <path d="M19.615 3.184c-3.604-.246-11.631-.245-15.23 0-3.897.266-4.356 2.62-4.385 8.816.029 6.185.484 8.549 4.385 8.816 3.6.245 11.626.246 15.23 0 3.897-.266 4.356-2.62 4.385-8.816-.029-6.185-.484-8.549-4.385-8.816zm-10.615 12.816v-8l8 3.993-8 4.007z"/>
        </svg>
        yt-dlp + ffmpeg
      </div>
      <h1 class="text-3xl font-extrabold tracking-tight sm:text-4xl text-white">Baixa YouTube</h1>
      <p class="mt-2 text-sm text-slate-400">Extraia e converta áudios em alta fidelidade localmente no seu computador.</p>
    </div>

    <!-- Main Card -->
    <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl backdrop-blur-sm relative overflow-hidden">
      <form id="convert-form" class="space-y-5">
        <div>
          <label for="url" class="block text-xs font-medium text-slate-300 uppercase tracking-wider mb-2">URL do Vídeo</label>
          <div class="relative">
            <input 
              type="url" 
              id="url" 
              name="url" 
              required
              placeholder="https://www.youtube.com/watch?v=..."
              class="w-full px-4 py-3 bg-slate-950/80 border border-slate-700 rounded-xl text-slate-100 placeholder-slate-500 text-sm focus:outline-none focus:ring-2 focus:ring-rose-500 focus:border-transparent transition-all"
            />
          </div>
        </div>

        <div>
          <label class="block text-xs font-medium text-slate-300 uppercase tracking-wider mb-2">Formato de Áudio</label>
          <div class="grid grid-cols-3 gap-3">
            <label class="relative flex items-center justify-center p-3 text-sm font-medium border rounded-xl cursor-pointer transition-all border-rose-500 bg-rose-500/10 text-rose-300 has-[:checked]:border-rose-500 has-[:checked]:bg-rose-500/20 has-[:checked]:text-white">
              <input type="radio" name="format" value="mp3" checked class="sr-only" />
              <span>MP3</span>
            </label>
            <label class="relative flex items-center justify-center p-3 text-sm font-medium border rounded-xl cursor-pointer transition-all border-slate-800 bg-slate-950/40 text-slate-400 hover:border-slate-700 has-[:checked]:border-rose-500 has-[:checked]:bg-rose-500/20 has-[:checked]:text-white">
              <input type="radio" name="format" value="m4a" class="sr-only" />
              <span>M4A</span>
            </label>
            <label class="relative flex items-center justify-center p-3 text-sm font-medium border rounded-xl cursor-pointer transition-all border-slate-800 bg-slate-950/40 text-slate-400 hover:border-slate-700 has-[:checked]:border-rose-500 has-[:checked]:bg-rose-500/20 has-[:checked]:text-white">
              <input type="radio" name="format" value="wav" class="sr-only" />
              <span>WAV</span>
            </label>
          </div>
        </div>

        <button 
          type="submit" 
          id="submit-btn"
          class="w-full flex items-center justify-center gap-2 py-3 px-4 bg-rose-600 hover:bg-rose-500 active:scale-[0.99] text-white font-semibold rounded-xl text-sm transition-all shadow-lg shadow-rose-600/25 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          <svg id="btn-icon" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
          </svg>
          <svg id="btn-spinner" class="hidden w-5 h-5 animate-spin" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span id="btn-text">Converter e Baixar</span>
        </button>
      </form>

      <!-- Status and Progress feedback -->
      <div id="status-card" class="hidden mt-6 p-4 rounded-xl border transition-all">
        <div class="flex items-start gap-3">
          <div id="status-icon" class="mt-0.5 shrink-0"></div>
          <div class="flex-1 min-w-0">
            <h4 id="status-title" class="text-sm font-semibold"></h4>
            <p id="status-desc" class="text-xs text-slate-400 mt-1 break-words"></p>
            <div id="download-actions" class="hidden mt-3">
              <a 
                id="manual-download-btn"
                href="#"
                class="inline-flex items-center gap-2 text-xs font-semibold px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white rounded-lg transition-all"
              >
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
                </svg>
                Baixar Novamente
              </a>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Cookies Card -->
    <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl backdrop-blur-sm mt-6">
      <h2 class="text-sm font-semibold text-slate-200 uppercase tracking-wider">Cookies do YouTube</h2>
      <p class="mt-2 text-xs text-slate-400 leading-relaxed">
        Alguns vídeos exigem sessão logada (bot-check do YouTube contra IPs de servidor).
        Exporte os cookies de um navegador <strong class="text-slate-300">logado no youtube.com</strong>
        (extensão "Get cookies.txt LOCALLY") e envie aqui — a validação é instantânea.
      </p>
      <form id="cookies-form" class="mt-4 flex flex-col sm:flex-row gap-3">
        <input type="file" id="cookies-file" accept=".txt" required
               class="flex-1 text-xs text-slate-400 file:mr-3 file:px-4 file:py-2 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-rose-600 file:text-white hover:file:bg-rose-500 file:cursor-pointer" />
        <button type="submit" id="cookies-btn"
                class="py-2 px-4 bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 font-semibold rounded-xl text-xs transition-all cursor-pointer disabled:opacity-50">
          Validar e Salvar
        </button>
      </form>
      <div id="cookies-status" class="hidden mt-4 p-3 rounded-xl border text-xs"></div>
    </div>

    <!-- Footer note -->
    <div class="text-center mt-6 text-xs text-slate-500">
      Processamento local • Sem upload externo • Exclusão automática de temporários
    </div>
  </div>

  <script>
    const form = document.getElementById('convert-form');
    const urlInput = document.getElementById('url');
    const submitBtn = document.getElementById('submit-btn');
    const btnText = document.getElementById('btn-text');
    const btnIcon = document.getElementById('btn-icon');
    const btnSpinner = document.getElementById('btn-spinner');
    const statusCard = document.getElementById('status-card');
    const statusIcon = document.getElementById('status-icon');
    const statusTitle = document.getElementById('status-title');
    const statusDesc = document.getElementById('status-desc');
    const downloadActions = document.getElementById('download-actions');
    const manualDownloadBtn = document.getElementById('manual-download-btn');

    // Radio styles handling
    document.querySelectorAll('input[name="format"]').forEach(radio => {
      radio.addEventListener('change', () => {
        document.querySelectorAll('input[name="format"]').forEach(r => {
          const label = r.closest('label');
          if (r.checked) {
            label.className = "relative flex items-center justify-center p-3 text-sm font-medium border rounded-xl cursor-pointer transition-all border-rose-500 bg-rose-500/20 text-white";
          } else {
            label.className = "relative flex items-center justify-center p-3 text-sm font-medium border rounded-xl cursor-pointer transition-all border-slate-800 bg-slate-950/40 text-slate-400 hover:border-slate-700";
          }
        });
      });
    });

    function setLoading(isLoading) {
      submitBtn.disabled = isLoading;
      if (isLoading) {
        btnText.textContent = "Baixando e convertendo áudio...";
        btnIcon.classList.add('hidden');
        btnSpinner.classList.remove('hidden');
      } else {
        btnText.textContent = "Converter e Baixar";
        btnIcon.classList.remove('hidden');
        btnSpinner.classList.add('hidden');
      }
    }

    function showStatus(type, title, desc, downloadUrl = null) {
      statusCard.classList.remove('hidden', 'bg-rose-500/10', 'border-rose-500/30', 'bg-emerald-500/10', 'border-emerald-500/30', 'bg-amber-500/10', 'border-amber-500/30');
      downloadActions.classList.add('hidden');

      if (type === 'loading') {
        statusCard.classList.add('bg-amber-500/10', 'border-amber-500/30');
        statusIcon.innerHTML = `<svg class="w-5 h-5 text-amber-400 animate-spin" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>`;
        statusTitle.textContent = title;
        statusTitle.className = "text-sm font-semibold text-amber-300";
      } else if (type === 'success') {
        statusCard.classList.add('bg-emerald-500/10', 'border-emerald-500/30');
        statusIcon.innerHTML = `<svg class="w-5 h-5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>`;
        statusTitle.textContent = title;
        statusTitle.className = "text-sm font-semibold text-emerald-300";
        if (downloadUrl) {
          downloadActions.classList.remove('hidden');
          manualDownloadBtn.href = downloadUrl;
        }
      } else {
        statusCard.classList.add('bg-rose-500/10', 'border-rose-500/30');
        statusIcon.innerHTML = `<svg class="w-5 h-5 text-rose-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>`;
        statusTitle.textContent = title;
        statusTitle.className = "text-sm font-semibold text-rose-300";
      }
      statusDesc.textContent = desc;
    }

    const FRIENDLY_ERROR_MESSAGE = 'Não foi possível baixar este vídeo agora. Tente outro link.';
    const STATUS_POLL_INTERVAL_MS = 1500;

    function wait(ms) {
      return new Promise((resolve) => setTimeout(resolve, ms));
    }

    function triggerAutoDownload(downloadUrl) {
      const downloadLink = document.createElement('a');
      downloadLink.href = downloadUrl;
      document.body.appendChild(downloadLink);
      downloadLink.click();
      document.body.removeChild(downloadLink);
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const url = urlInput.value.trim();
      const selectedFormat = document.querySelector('input[name="format"]:checked').value;

      if (!url) return;

      setLoading(true);
      showStatus('loading', 'Processando com yt-dlp e ffmpeg', 'Aguarde enquanto extraímos e convertemos a faixa de áudio...');

      try {
        const response = await fetch('/api/convert', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url: url, format: selectedFormat })
        });

        let data = null;
        try {
          data = await response.json();
        } catch (parseErr) {
          data = null;
        }

        if (!response.ok || !data || !data.task_id) {
          showStatus('error', 'Falha na Conversão', FRIENDLY_ERROR_MESSAGE);
          return;
        }

        const statusUrl = data.status_url || `/api/status/${data.task_id}`;
        let statusData = null;

        while (true) {
          const statusResponse = await fetch(statusUrl);
          if (!statusResponse.ok) {
            showStatus('error', 'Falha na Conversão', FRIENDLY_ERROR_MESSAGE);
            return;
          }

          statusData = await statusResponse.json();

          if (statusData.status === 'completed') {
            if (!statusData.download_url) {
              showStatus('error', 'Falha na Conversão', FRIENDLY_ERROR_MESSAGE);
              return;
            }
            showStatus('success', 'Conversão Concluída!', 'Seu áudio está pronto para baixar.', statusData.download_url);
            triggerAutoDownload(statusData.download_url);
            return;
          }

          if (statusData.status === 'failed') {
            showStatus('error', 'Falha na Conversão', FRIENDLY_ERROR_MESSAGE);
            return;
          }

          showStatus('loading', 'Processando com yt-dlp e ffmpeg', 'Status: processando...');
          await wait(STATUS_POLL_INTERVAL_MS);
        }
      } catch (err) {
        showStatus('error', 'Falha na Conversão', FRIENDLY_ERROR_MESSAGE);
      } finally {
        setLoading(false);
      }
    });

    // Cookies upload — validação instantânea no servidor
    const cookiesForm = document.getElementById('cookies-form');
    const cookiesFile = document.getElementById('cookies-file');
    const cookiesBtn = document.getElementById('cookies-btn');
    const cookiesStatus = document.getElementById('cookies-status');

    function cookiesStatusRender(tipo, texto) {
      const estilos = {
        loading: ['bg-amber-500/10', 'border-amber-500/30', 'text-amber-300'],
        ok: ['bg-emerald-500/10', 'border-emerald-500/30', 'text-emerald-300'],
        erro: ['bg-rose-500/10', 'border-rose-500/30', 'text-rose-300'],
      };
      cookiesStatus.classList.remove('hidden');
      cookiesStatus.className = 'mt-4 p-3 rounded-xl border text-xs ' + estilos[tipo].join(' ');
      cookiesStatus.textContent = texto;
    }

    cookiesForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!cookiesFile.files.length) return;
      cookiesBtn.disabled = true;
      cookiesBtn.textContent = 'Validando...';
      cookiesStatusRender('loading', 'Validando arquivo...');
      try {
        const fd = new FormData();
        fd.append('file', cookiesFile.files[0]);
        const response = await fetch('/api/cookies', { method: 'POST', body: fd });
        const data = await response.json();
        if (response.ok) {
          cookiesStatusRender('ok', '✔ ' + data.mensagem + ' (' + data.cookies + ' cookies detectados)');
        } else {
          cookiesStatusRender('erro', '✘ ' + (data.detail || 'Falha ao validar o arquivo.'));
        }
      } catch (err) {
        cookiesStatusRender('erro', '✘ Erro de conexão ao enviar o arquivo.');
      } finally {
        cookiesBtn.disabled = false;
        cookiesBtn.textContent = 'Validar e Salvar';
      }
    });
  </script>
</body>
</html>

```

## 2. Baseline da suíte (`--collect-only`)

- `.venv/bin/pytest --collect-only -q` → `43 tests collected — 0.23s`
- `tests/test_api.py` → `30 tests collected — 0.21s`
- `tests/test_downloader.py` → `13 tests collected — 0.01s`

## 3. Baseline do grep de resíduos (RF-04)

Comando:

```sh
git grep -niE "adsense|adsbygoogle|ads\.txt|ca-pub|pub-2371359565933407|googlesyndication" -- app tests README.md
```

Saída (13 linhas):

```text
app/main.py:68:ADS_TXT_LINE = "google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0"
app/main.py:71:@app.get("/ads.txt", response_class=PlainTextResponse)
app/main.py:73:    ads_file = os.path.join(STATIC_DIR, "ads.txt")
app/static/ads.txt:1:google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0
app/static/index.html:14:  <!-- Google AdSense - verificação de propriedade -->
app/static/index.html:15:  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>
tests/test_api.py:30:ADS_TXT_LINE = "google.com, pub-2371359565933407, DIRECT, f08c47fec0942fa0"
tests/test_api.py:31:ADS_SCRIPT_CLIENT = "adsbygoogle.js?client=ca-pub-2371359565933407"
tests/test_api.py:44:        response = await client.get("/ads.txt")
tests/test_api.py:50:    ads_path = os.path.join(STATIC_DIR, "ads.txt")
tests/test_api.py:68:        '<script async src="https://pagead2.googlesyndication.com/pagead/js/'
tests/test_api.py:69:        'adsbygoogle.js?client=ca-pub-2371359565933407" crossorigin="anonymous"></script>'
tests/test_api.py:84:        assert "adsbygoogle" not in match.group(0)
```

## 4. Baseline de hashes (RNF-03)

Comando:

```sh
sha256sum requirements.txt pytest.ini
```

Saída:

```text
1be01884a939e6d9b2aa8ea7bb6581025740d283435356382c2ffd4dc03b7030  requirements.txt
d519cf350584983132931b08391d034882c1c2e5467c3afbaef8977181e00177  pytest.ini
```
