/* EVENTFLOW Interactive Data Tables (Sort, Search, Pagination & Export) */
(function () {
  const EF = (window.EventFlow = window.EventFlow || {});

  EF.createTableController = function ({
    tableId,
    searchInputId,
    paginationId,
    pageSize = 8,
    columns = [],
    rowActions = null,
    emptyText = "No records found.",
  }) {
    let rawData = [];
    let filteredData = [];
    let sortKey = null;
    let sortAsc = true;
    let currentPage = 1;

    const table = document.getElementById(tableId);
    const searchInput = searchInputId ? document.getElementById(searchInputId) : null;
    const paginationEl = paginationId ? document.getElementById(paginationId) : null;

    function applyFilterAndSort() {
      const q = searchInput ? searchInput.value.trim().toLowerCase() : "";
      filteredData = q
        ? rawData.filter((row) =>
            columns.some((col) => String(row[col.key] ?? "").toLowerCase().includes(q))
          )
        : [...rawData];

      if (sortKey) {
        filteredData.sort((a, b) => {
          const av = String(a[sortKey] ?? "").toLowerCase();
          const bv = String(b[sortKey] ?? "").toLowerCase();
          return sortAsc ? av.localeCompare(bv, undefined, { numeric: true }) : bv.localeCompare(av, undefined, { numeric: true });
        });
      }
      render();
    }

    function render() {
      if (!table) return;
      const thead = table.querySelector("thead");
      const tbody = table.querySelector("tbody");
      if (thead && !thead.dataset.bound) {
        thead.dataset.bound = "1";
        thead.innerHTML = `<tr>${columns
          .map((c) => `<th data-sort-key="${c.key}">${EF.escapeHtml(c.label)}</th>`)
          .join("")}${rowActions ? "<th>Actions</th>" : ""}</tr>`;
        thead.addEventListener("click", (e) => {
          const th = e.target.closest("th[data-sort-key]");
          if (!th) return;
          const key = th.getAttribute("data-sort-key");
          if (sortKey === key) sortAsc = !sortAsc;
          else {
            sortKey = key;
            sortAsc = true;
          }
          applyFilterAndSort();
        });
      }

      const totalPages = Math.max(1, Math.ceil(filteredData.length / pageSize));
      if (currentPage > totalPages) currentPage = totalPages;
      const start = (currentPage - 1) * pageSize;
      const slice = filteredData.slice(start, start + pageSize);

      if (!slice.length) {
        tbody.innerHTML = `<tr><td colspan="${columns.length + (rowActions ? 1 : 0)}" style="text-align:center;padding:28px;color:var(--text-muted);">${EF.escapeHtml(emptyText)}</td></tr>`;
      } else {
        tbody.innerHTML = slice
          .map((row) => {
            const cells = columns
              .map((c) => `<td>${c.render ? c.render(row) : EF.escapeHtml(row[c.key] ?? "")}</td>`)
              .join("");
            const actionsCell = rowActions ? `<td>${rowActions(row)}</td>` : "";
            return `<tr>${cells}${actionsCell}</tr>`;
          })
          .join("");
      }

      if (paginationEl) {
        paginationEl.innerHTML = `
          <span class="text-muted">Showing ${slice.length} of ${filteredData.length}</span>
          <div style="display:flex;gap:6px;">
            <button type="button" class="btn btn-secondary btn-sm" data-tbl-prev ${currentPage <= 1 ? "disabled" : ""}>Prev</button>
            <span class="badge badge-neutral">Page ${currentPage} / ${totalPages}</span>
            <button type="button" class="btn btn-secondary btn-sm" data-tbl-next ${currentPage >= totalPages ? "disabled" : ""}>Next</button>
          </div>
        `;
        const prevBtn = paginationEl.querySelector("[data-tbl-prev]");
        const nextBtn = paginationEl.querySelector("[data-tbl-next]");
        if (prevBtn) prevBtn.onclick = () => { if (currentPage > 1) { currentPage--; render(); } };
        if (nextBtn) nextBtn.onclick = () => { if (currentPage < totalPages) { currentPage++; render(); } };
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", () => {
        currentPage = 1;
        applyFilterAndSort();
      });
    }

    return {
      setData(rows) {
        rawData = rows || [];
        currentPage = 1;
        applyFilterAndSort();
      },
    };
  };
})();
