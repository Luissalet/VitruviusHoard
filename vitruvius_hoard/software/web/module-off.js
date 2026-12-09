// The "module is off" page: one explicit click turns the module on through the workbench's own control, then the
// same address (hash included) is loaded again so the item it named opens.
const main = document.querySelector('main.module-off');
const status = document.getElementById('status');
const enable = document.getElementById('enable');
const reload = document.getElementById('reload');
if (reload) reload.addEventListener('click', () => location.reload());
if (main && enable) {
  enable.addEventListener('click', async () => {
    const label = enable.textContent;
    enable.disabled = true;
    enable.textContent = enable.dataset.busy || label;
    try {
      const response = await fetch('/api/ui/call', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: 'software_module_set', arguments: {
          module: main.dataset.module, enabled: true, automatic: main.dataset.automatic === 'true' } }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.error || body.detail || String(response.status));
      location.reload();
    } catch (error) {
      status.textContent = (main.dataset.failed || '') + (error && error.message ? error.message : String(error));
      enable.disabled = false;
      enable.textContent = label;
    }
  });
}
