// Floating "Download" button, shown when the page has a video
const button = document.createElement("button");
button.textContent = "⬇ Download";
button.style.cssText =
  "position:fixed;right:20px;bottom:20px;z-index:2147483647;padding:10px 16px;" +
  "background:#1a73e8;color:#fff;border:0;border-radius:20px;cursor:pointer;display:none";
button.onclick = () => chrome.runtime.sendMessage({ url: location.href });
document.documentElement.appendChild(button);
setInterval(() => {
  button.style.display = document.querySelector("video") ? "block" : "none";
}, 1500);
