/* Escape HTML compartido por las vistas clasicas (dashboard, leads): cargar antes que ellas. */
window.FlowEsc = function (s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
};
