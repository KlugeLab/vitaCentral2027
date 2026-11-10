/* Mensajes temporales de ingreso: desaparecen exactamente a los 60 segundos.
   Los avisos de errores y operaciones normales no se ocultan por este mecanismo. */
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.sc-auto-hide[data-dismiss-ms]').forEach(function (notice) {
    var ms = parseInt(notice.dataset.dismissMs, 10);
    if (!Number.isFinite(ms) || ms < 1) return;
    window.setTimeout(function () {
      notice.classList.add('sc-fade-out');
      window.setTimeout(function () { notice.remove(); }, 350);
    }, ms);
  });
});
