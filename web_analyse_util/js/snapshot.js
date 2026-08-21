(function () {
  function ownText(el) {
    var s = "";
    for (var i = 0; i < el.childNodes.length; i++) {
      var node = el.childNodes[i];
      if (node.nodeType === Node.TEXT_NODE) {
        s += node.nodeValue;
      }
    }
    s = s.replace(/\s+/g, " ").trim();
    return s.length > 500 ? s.slice(0, 500) + "…" : s;
  }

  function rectOf(el) {
    var r = el.getBoundingClientRect();
    return {
      x: Math.round(r.x),
      y: Math.round(r.y),
      w: Math.round(r.width),
      h: Math.round(r.height)
    };
  }

  function computedStyleOf(el) {
    var cs = getComputedStyle(el);
    return {
      display: cs.display,
      visibility: cs.visibility,
      position: cs.position,
      zIndex: cs.zIndex,
      overflow: cs.overflow,
      opacity: cs.opacity
    };
  }

  function attrsOf(el) {
    var out = {};
    for (var i = 0; i < el.attributes.length; i++) {
      var attr = el.attributes[i];
      out[attr.name] = attr.value;
    }
    return out;
  }

  function walkDom() {
    var nodes = [];
    var all = document.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      nodes.push({
        tag: el.tagName.toLowerCase(),
        id: el.id || "",
        cls: typeof el.className === "string" ? el.className : "",
        text: ownText(el),
        rect: rectOf(el),
        style: computedStyleOf(el),
        attrs: attrsOf(el)
      });
    }
    return nodes;
  }

  function collectStylesheets() {
    var css = "";
    try {
      for (var i = 0; i < document.styleSheets.length; i++) {
        var rules = document.styleSheets[i].cssRules || document.styleSheets[i].rules;
        if (!rules) {
          continue;
        }
        for (var j = 0; j < rules.length; j++) {
          css += rules[j].cssText + "\n";
        }
      }
    } catch (e) {}
    return css;
  }

  function collectMedia() {
    var out = {
      videos: [],
      audios: [],
      images: [],
      progresses: [],
      inputs: [],
      textareas: [],
      selects: []
    };

    document.querySelectorAll("video").forEach(function (v) {
      out.videos.push({
        src: v.currentSrc || v.src,
        poster: v.poster,
        duration: v.duration,
        controls: v.controls,
        rect: rectOf(v)
      });
    });

    document.querySelectorAll("audio").forEach(function (a) {
      out.audios.push({
        src: a.currentSrc || a.src,
        controls: a.controls,
        rect: rectOf(a)
      });
    });

    document.querySelectorAll("img").forEach(function (img) {
      out.images.push({ src: img.currentSrc || img.src, alt: img.alt, rect: rectOf(img) });
    });

    document.querySelectorAll("progress").forEach(function (p) {
      out.progresses.push({ value: p.value, max: p.max, rect: rectOf(p) });
    });

    document.querySelectorAll("input").forEach(function (inp) {
      out.inputs.push({
        type: inp.type,
        name: inp.name,
        value: inp.value,
        placeholder: inp.placeholder,
        rect: rectOf(inp)
      });
    });

    document.querySelectorAll("textarea").forEach(function (t) {
      out.textareas.push({
        name: t.name,
        value: t.value,
        placeholder: t.placeholder,
        rect: rectOf(t)
      });
    });

    document.querySelectorAll("select").forEach(function (s) {
      var options = [];
      for (var k = 0; k < s.options.length; k++) {
        options.push({
          value: s.options[k].value,
          text: s.options[k].text,
          selected: s.options[k].selected
        });
      }
      out.selects.push({ name: s.name, value: s.value, options: options, rect: rectOf(s) });
    });

    return out;
  }

  return JSON.stringify({
    url: location.href,
    title: document.title,
    html: document.documentElement.outerHTML,
    css: collectStylesheets(),
    dom: walkDom(),
    media: collectMedia(),
    network: window.__capturedNetwork || [],
    viewport: { width: window.innerWidth, height: window.innerHeight },
    scroll: {
      width: document.documentElement.scrollWidth,
      height: document.documentElement.scrollHeight
    }
  });
})();
