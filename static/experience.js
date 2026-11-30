(function () {
  "use strict";
  // Retire the former global display switch, including saved preferences.
  document.documentElement.removeAttribute("data-display");
  try { localStorage.removeItem("adc-display-mode"); } catch (_) {}
  document.querySelectorAll(".print-page").forEach(function (button) {
    button.addEventListener("click", function () { window.print(); });
    button.hidden = false;
  });

  const banner = document.createElement("div");
  const status = document.createElement("span");
  const dismiss = document.createElement("button");
  banner.className = "network-notice no-print";
  banner.hidden = true;
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  dismiss.type = "button";
  dismiss.textContent = "关闭网络提示";
  dismiss.hidden = true;
  dismiss.addEventListener("click", function () {
    banner.hidden = true;
    status.textContent = "";
  });
  banner.append(status, dismiss);
  const skip = document.body.querySelector(".skip");
  if (skip) skip.after(banner);
  else document.body.prepend(banner);

  function showNetworkState(online) {
    banner.hidden = false;
    dismiss.hidden = !online;
    status.textContent = online ? "网络已恢复，请刷新页面确认最新办理状态" :
      "当前网络已断开，请勿重复提交；网络恢复后请先刷新核对结果";
  }
  window.addEventListener("offline", function () { showNetworkState(false); });
  window.addEventListener("online", function () { showNetworkState(true); });
  if (navigator.onLine === false) showNetworkState(false);
})();
