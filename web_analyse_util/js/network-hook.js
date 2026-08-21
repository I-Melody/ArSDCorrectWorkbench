(function () {
  var STORAGE_KEY = "__capturedNetwork";
  var MAX_BODY = 1000000;

  function loadPersisted() {
    try {
      var raw = sessionStorage.getItem(STORAGE_KEY);
      if (raw) {
        var arr = JSON.parse(raw);
        if (Array.isArray(arr)) {
          return arr;
        }
      }
    } catch (e) {}
    return [];
  }

  function persist(entries) {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
    } catch (e) {}
  }

  window.__capturedNetwork = loadPersisted();

  function record(entry) {
    entry.timestamp = Date.now();
    window.__capturedNetwork.push(entry);
    persist(window.__capturedNetwork);
  }

  function isMedia(url, contentType) {
    if (/\.(mp4|webm|ogg|mp3|wav|m4a|aac|flac|png|jpe?g|gif|webp|bmp|woff2?|ttf|otf|eot)([?#]|$)/i.test(url || "")) {
      return true;
    }
    if (contentType) {
      var ct = String(contentType).toLowerCase();
      if (ct.indexOf("video/") === 0 || ct.indexOf("audio/") === 0 || ct.indexOf("image/") === 0) {
        return true;
      }
    }
    return false;
  }

  function cap(text) {
    if (text == null) {
      return text;
    }
    if (text.length > MAX_BODY) {
      return text.slice(0, MAX_BODY) + "\n…[truncated]";
    }
    return text;
  }

  function normalizeHeaders(headers) {
    var out = {};
    if (!headers) {
      return out;
    }
    if (typeof headers.forEach === "function") {
      try {
        headers.forEach(function (value, key) {
          out[key] = value;
        });
        return out;
      } catch (e) {}
    }
    if (typeof headers === "object") {
      for (var key in headers) {
        if (Object.prototype.hasOwnProperty.call(headers, key)) {
          out[key] = headers[key];
        }
      }
    }
    return out;
  }

  function serialize(body) {
    if (body === null || body === undefined) {
      return null;
    }
    if (typeof body === "string") {
      return body;
    }
    try {
      return JSON.stringify(body);
    } catch (e) {
      return String(body);
    }
  }

  var xhrOpen = XMLHttpRequest.prototype.open;
  var xhrSend = XMLHttpRequest.prototype.send;
  var xhrSetHeader = XMLHttpRequest.prototype.setRequestHeader;

  XMLHttpRequest.prototype.open = function (method, url) {
    this.__net = { method: String(method), url: String(url), requestHeaders: {} };
    return xhrOpen.apply(this, arguments);
  };

  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (this.__net) {
      this.__net.requestHeaders[name] = value;
    }
    return xhrSetHeader.apply(this, arguments);
  };

  XMLHttpRequest.prototype.send = function (body) {
    var xhr = this;
    if (xhr.__net) {
      xhr.__net.requestBody = serialize(body);
      var start = Date.now();
      xhr.addEventListener("load", function () {
        var contentType = xhr.getResponseHeader("content-type") || "";
        if (isMedia(xhr.__net.url, contentType)) {
          return;
        }
        record({
          type: "xhr",
          method: xhr.__net.method,
          url: xhr.__net.url,
          requestHeaders: xhr.__net.requestHeaders,
          requestBody: xhr.__net.requestBody,
          status: xhr.status,
          statusText: xhr.statusText,
          responseHeaders: xhr.getAllResponseHeaders(),
          responseBody: cap(xhr.responseText),
          duration: Date.now() - start
        });
      });
    }
    return xhrSend.apply(this, arguments);
  };

  if (typeof window.fetch === "function") {
    var originalFetch = window.fetch;
    window.fetch = function (input, init) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      var method = (init && init.method) || "GET";
      var requestHeaders = normalizeHeaders(init && init.headers);
      var requestBody = serialize(init && init.body);
      var start = Date.now();

      return originalFetch.apply(this, arguments).then(function (response) {
        var contentType = response.headers.get("content-type") || "";
        if (isMedia(url, contentType)) {
          return response;
        }
        response
          .clone()
          .text()
          .then(function (text) {
            var responseHeaders = {};
            response.headers.forEach(function (value, key) {
              responseHeaders[key] = value;
            });
            record({
              type: "fetch",
              method: String(method).toUpperCase(),
              url: String(url),
              requestHeaders: requestHeaders,
              requestBody: requestBody,
              status: response.status,
              statusText: response.statusText,
              responseHeaders: responseHeaders,
              responseBody: cap(text),
              duration: Date.now() - start
            });
          })
          .catch(function () {});
        return response;
      });
    };
  }
})();
