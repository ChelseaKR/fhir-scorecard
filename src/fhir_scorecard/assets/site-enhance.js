/* Progressive-enhancement UX for FHIR Scorecard static pages.
 * Zero dependencies; static HTML remains complete and accessible without JS.
 */
(function () {
  "use strict";

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== null && attrs[k] !== undefined) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  /* 1. Instant client-side search on large static tables (>= 6 rows). */
  function enhanceTables() {
    var tables = document.querySelectorAll("main table.usa-table");
    var idx = 0;
    tables.forEach(function (table) {
      if (table.hasAttribute("data-no-filter")) return;
      var tbody = table.tBodies && table.tBodies[0];
      if (!tbody || tbody.rows.length < 6) return;
      idx += 1;
      var rows = Array.prototype.slice.call(tbody.rows);
      var inputId = "table-filter-" + idx;
      var bar = el("div", { class: "table-filter-bar" });
      var label = el("label", { class: "usa-label", for: inputId }, "Filter rows");
      var input = el("input", {
        class: "usa-input table-filter-input",
        id: inputId,
        type: "search",
        placeholder: "Type a payer, state, grade, or vendor...",
        autocomplete: "off",
      });
      var status = el(
        "span",
        { class: "table-filter-status", role: "status", "aria-live": "polite" },
        "Showing " + rows.length + " of " + rows.length
      );
      bar.appendChild(label);
      bar.appendChild(input);
      bar.appendChild(status);
      var anchor = table.closest(".usa-table-container--scrollable") || table;
      anchor.parentNode.insertBefore(bar, anchor);

      input.addEventListener("input", function () {
        var q = input.value.trim().toLowerCase();
        var shown = 0;
        rows.forEach(function (row) {
          var match = !q || row.textContent.toLowerCase().indexOf(q) !== -1;
          row.hidden = !match;
          if (match) shown += 1;
        });
        status.textContent = "Showing " + shown + " of " + rows.length;
      });
    });
  }

  /* 2. Interactive hover/focus readout for the 51-jurisdiction US SVG map. */
  function enhanceMap() {
    var svgs = document.querySelectorAll('svg[data-interactive-map="true"]');
    svgs.forEach(function (svg) {
      var readout = el(
        "p",
        { class: "map-tooltip", role: "status", "aria-live": "polite" },
        "Hover or focus any state tile to inspect its verified issuer count; select to open its cohort."
      );
      svg.parentNode.insertBefore(readout, svg);
      var links = svg.querySelectorAll("a[aria-label]");
      links.forEach(function (link) {
        var label = link.getAttribute("aria-label") || "";
        function show() {
          readout.textContent = label + " — select to open cohort page.";
        }
        link.addEventListener("mouseenter", show);
        link.addEventListener("focus", show);
      });
    });
  }

  /* 3. Side-by-side endpoint comparison (/compare/). */
  function enhanceCompare() {
    var root = document.getElementById("compare-tool");
    if (!root) return;
    var prefix = root.getAttribute("data-site-prefix") || "";
    var form = document.getElementById("compare-form");
    var selA = document.getElementById("compare-a");
    var selB = document.getElementById("compare-b");
    var out = document.getElementById("compare-output");
    if (!form || !selA || !selB || !out) return;

    function validId(id) {
      return typeof id === "string" && /^[a-z0-9][a-z0-9_-]*$/i.test(id);
    }

    function fetchEndpoint(id) {
      return fetch(prefix + "/api/endpoint/" + encodeURIComponent(id) + ".json").then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status + " for " + id);
        return r.json();
      });
    }

    function row(label, valA, valB) {
      var tr = el("tr");
      tr.appendChild(el("th", { scope: "row" }, label));
      tr.appendChild(el("td", null, valA));
      tr.appendChild(el("td", null, valB));
      return tr;
    }

    function dimScore(doc, key) {
      var dims = doc.dimensions || [];
      for (var i = 0; i < dims.length; i += 1) {
        if (dims[i].key === key) {
          return dims[i].score === null || dims[i].score === undefined
            ? "not observed"
            : dims[i].score + " / 100";
        }
      }
      return "—";
    }

    function mapByKey(list) {
      var m = {};
      (list || []).forEach(function (item) {
        if (item && item.key) m[item.key] = item;
      });
      return m;
    }

    function renderComparison(docA, docB) {
      out.textContent = "";
      var epA = docA.endpoint || {};
      var epB = docB.endpoint || {};
      var wrap = el("div", { class: "usa-table-container--scrollable", tabindex: "0" });
      var table = el("table", { class: "usa-table usa-table--striped", "data-no-filter": "true" });
      table.appendChild(
        el("caption", null, "Side-by-side public discovery comparison (observational)")
      );
      var thead = el("thead");
      var hrow = el("tr");
      hrow.appendChild(el("th", { scope: "col" }, "Metric"));
      hrow.appendChild(el("th", { scope: "col" }, epA.name || epA.endpoint_id));
      hrow.appendChild(el("th", { scope: "col" }, epB.name || epB.endpoint_id));
      thead.appendChild(hrow);
      table.appendChild(thead);

      var tbody = el("tbody");
      tbody.appendChild(row("Category", epA.kind || "—", epB.kind || "—"));
      tbody.appendChild(row("Letter grade", epA.grade || "—", epB.grade || "—"));
      tbody.appendChild(
        row("Answered /metadata", epA.reachable ? "Yes" : "No", epB.reachable ? "Yes" : "No")
      );
      tbody.appendChild(
        row("Reachability score", dimScore(docA, "reachability"), dimScore(docB, "reachability"))
      );
      tbody.appendChild(
        row("Transparency score", dimScore(docA, "transparency"), dimScore(docB, "transparency"))
      );
      tbody.appendChild(
        row("Interop readiness score", dimScore(docA, "interop"), dimScore(docB, "interop"))
      );

      var igA = mapByKey((docA.ig_readiness || {}).tracks);
      var igB = mapByKey((docB.ig_readiness || {}).tracks);
      Object.keys(igA).forEach(function (k) {
        var title = "IG: " + (igA[k].short_label || k);
        tbody.appendChild(
          row(title, igA[k].state_text || igA[k].state || "—", (igB[k] && (igB[k].state_text || igB[k].state)) || "—")
        );
      });

      var dA = mapByKey((docA.discovery_diagnostics || {}).answers);
      var dB = mapByKey((docB.discovery_diagnostics || {}).answers);
      Object.keys(dA).forEach(function (k) {
        var title = "Diagnostic: " + (dA[k].asks || k);
        tbody.appendChild(
          row(title, dA[k].answer_text || dA[k].state || "—", (dB[k] && (dB[k].answer_text || dB[k].state)) || "—")
        );
      });

      table.appendChild(tbody);
      wrap.appendChild(table);
      out.appendChild(wrap);

      if (epA.kind && epB.kind && epA.kind !== epB.kind) {
        out.appendChild(
          el(
            "p",
            { class: "usa-hint" },
            "Note: these endpoints belong to different categories (" +
              epA.kind +
              " vs. " +
              epB.kind +
              "). Grades are comparable within a category only."
          )
        );
      }

      var links = el("p");
      links.appendChild(
        el("a", { href: prefix + "/endpoint/" + encodeURIComponent(epA.endpoint_id) + "/" }, "Open " + (epA.name || epA.endpoint_id) + " scorecard")
      );
      links.appendChild(document.createTextNode(" · "));
      links.appendChild(
        el("a", { href: prefix + "/endpoint/" + encodeURIComponent(epB.endpoint_id) + "/" }, "Open " + (epB.name || epB.endpoint_id) + " scorecard")
      );
      out.appendChild(links);
    }

    function run(idA, idB, pushUrl) {
      if (!validId(idA) || !validId(idB)) return;
      if (pushUrl && window.history && window.history.replaceState) {
        var url = new URL(window.location.href);
        url.searchParams.set("a", idA);
        url.searchParams.set("b", idB);
        window.history.replaceState(null, "", url.toString());
      }
      out.textContent = "Loading public endpoint records...";
      Promise.all([fetchEndpoint(idA), fetchEndpoint(idB)])
        .then(function (pair) {
          renderComparison(pair[0], pair[1]);
        })
        .catch(function (err) {
          out.textContent = "Could not load comparison: " + err.message;
        });
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      run(selA.value, selB.value, true);
    });

    var params = new URLSearchParams(window.location.search);
    var initA = params.get("a");
    var initB = params.get("b");
    if (initA && selA.querySelector('option[value="' + initA + '"]')) selA.value = initA;
    if (initB && selB.querySelector('option[value="' + initB + '"]')) selB.value = initB;
    if (selA.value && selB.value) {
      run(selA.value, selB.value, false);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      enhanceTables();
      enhanceMap();
      enhanceCompare();
    });
  } else {
    enhanceTables();
    enhanceMap();
    enhanceCompare();
  }
})();
