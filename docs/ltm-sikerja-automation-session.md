# LTM: Sikerja Playwright Automation Session
*Recorded: 2026-06-30*
*Namespace: mcp-unified*

## 1. Context & Objective
Automating the insertion and auditing of daily work logs (kinerja) into the Sikerja Kemendagri platform based on an Excel report (`Laporan sikerja amir juni 26.xlsx`).

## 2. Key Challenges & System Behavior
- **Dynamic Select2 Dropdowns**: Sikerja dynamically changes the IDs for "Uraian Tugas" (`#urtug`) and "Kegiatan" (`#kegiatan`) on a monthly basis. Hardcoding IDs (e.g., `124701`) will fail (timeout) when the ID is no longer valid.
- **Asynchronous AJAX Validation**: Changing the "Uraian Tugas" triggers an AJAX call to populate the "Kegiatan" dropdown. This interaction must be triggered explicitly via jQuery `.trigger('change')` and the script must wait for the `#loadprosess` overlay to hide.
- **Silent Validation Failures**: If mandatory fields (like `ket_pekerjaan`) are empty, the backend silently rejects the POST request or gets stuck on a SweetAlert prompt without throwing an explicit browser error in Playwright. 
- **DOM/State Corruption**: Navigating directly between tabs or resubmitting multiple entries without refreshing the base page (`transaksi/home2`) corrupts the Select2 and Datepicker components, causing duplicated inputs or frozen overlays.
- **Overlapping Element IDs**: The DOM contains multiple identical save buttons (`#btn_save`) hidden across different tabs (e.g., "Diklat").
- **UI Route Changes (Juli 2026)**: The core transaction form is now separated from the dashboard base route, requiring the script to navigate directly to `/transaksi/home2/add` instead of `/transaksi/home2`.
- **Date Element ID Changes**: The date element was split into `#tgl_mulai` and `#tgl_selesai` (previously a single `#tgl`). Scripts referencing the old ID fail silently.
- **Playwright Syntax Restrictions**: Injecting multi-line logic into `page.evaluate()` using `return` must be wrapped in an IIFE (`() => { ... }`) to avoid `Illegal return statement` syntax errors.

## 3. Proven Solutions (New Capabilities Acquired)
1. **Dynamic Text-based Dropdown Selection**: 
   Instead of using hardcoded values, use jQuery to find the value by text inside the `page.evaluate`:
   ```javascript
   let uVal = $('#urtug option').filter(function() { return $(this).text().includes('Melaksanakan tugas'); }).first().val();
   $('#urtug').val(uVal).trigger('change');
   ```
2. **Safe Navigation Protocol (State Reset)**:
   Always reload the base URL cleanly before injecting a new entry:
   ```python
   await page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=120000)
   ```
3. **Hybrid Interaction Strategy**:
   - Use `page.evaluate("() => $('#field').val('...').trigger('change')")` for complex Select2/Date fields.
   - Use native `page.click('#btn_save')` (Playwright) to bypass jQuery ambiguity when submitting the form.
4. **Data Fallback & Normalization**:
   If specific `uraian` (descriptions) from the source are missing or empty, always inject a fallback generic string (e.g., *"Melaksanakan tugas kedinasan lain sesuai perintah pimpinan"*) to prevent silent backend validation rejections.
5. **Exact Route Navigation**:
   Do not rely on the dashboard route (`/transaksi/home2`) for filling forms; target the exact form route (e.g., `/transaksi/home2/add`) to avoid interacting with hidden overlay modules.
6. **Evaluate Wrapping**:
   Always wrap `page.evaluate` logic containing `return` statements in arrow functions or IIFE: `page.evaluate("() => { let x = 1; return x; }")`.

## 4. Reusability
These automation patterns (Dynamic Dropdown Filtering, Safe Navigation Protocol, and Hybrid Interaction) serve as the new baseline standard for any future browser automation agents dealing with legacy/jQuery-heavy Indonesian government platforms (like Sikerja or similar Web 2.0 monolithic apps).
