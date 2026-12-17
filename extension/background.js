async function send(url) {
  try {
    await fetch("http://127.0.0.1:47821", { method: "POST", headers: { "X-IDM": "1" }, body: url });
    chrome.action.setBadgeText({ text: "OK" });
  } catch {
    chrome.action.setBadgeText({ text: "OFF" }); // the app is not running
  }
  setTimeout(() => chrome.action.setBadgeText({ text: "" }), 3000);
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "download",
    title: "Download with My Downloader",
    contexts: ["page", "link", "video", "image"],
  });
});

chrome.contextMenus.onClicked.addListener((info) => send(info.linkUrl || info.pageUrl));
chrome.action.onClicked.addListener((tab) => send(tab.url));
chrome.runtime.onMessage.addListener((message) => send(message.url));
