// The same worksheet runs in the HTML and React listing forms.
class BodyInspection extends HTMLElement {
  #report = { parts: {}, comments: "" };
  #selected = "front_bumper";
  #photos = [];
  #preview = 0;
  #schema;
  #buttons = new Map();

  get value() {
    return this.#report;
  }

  set value(report) {
    this.#report = structuredClone(report || { parts: {}, comments: "" });
    if (this.#schema) this.showReport();
  }

  set photos(urls) {
    this.#photos = urls || [];
    if (this.#schema) this.showPart();
  }

  async connectedCallback() {
    if (this.#schema) return;
    this.textContent = "Loading vehicle walk-around…";
    try {
      const response = await fetch("/api/sell/config");
      if (!response.ok) throw new Error();
      this.#schema = (await response.json()).inspection;
      this.build();
      this.showReport();
    } catch {
      this.textContent = "Could not load the walk-around. Reload the page to review the body panels.";
    }
  }

  build() {
    this.innerHTML = `
      <h3>Vehicle walk-around</h3>
      <p>Choose a part to review its condition. Left and right are from the driver's seat, facing forward.</p>
      <div class="walk-key">
        <span>Not visible</span><span>Clear</span><span>Review</span><span>Damage</span>
      </div>
      <div class="walk-layout">
        <div class="walk-car" role="group" aria-label="Vehicle viewed from above, front at top"></div>
        <div class="walk-editor">
          <label>Body part<select class="walk-part"></select></label>
          <label>Condition<select class="walk-condition"></select></label>
          <label>Part notes<textarea class="walk-note" rows="2" maxlength="240" placeholder="Describe the location and size of any damage"></textarea></label>
          <figure hidden>
            <img alt="Uploaded vehicle view">
            <figcaption></figcaption>
            <button type="button">Next photo</button>
          </figure>
        </div>
      </div>
      <label>Inspection comments<textarea class="walk-comments" rows="2" maxlength="1500" placeholder="Overall condition or areas to check in person"></textarea></label>
      <details><summary>Review all parts</summary><div class="walk-summary"></div></details>`;
    const car = this.querySelector(".walk-car");
    const part = this.querySelector(".walk-part");
    const condition = this.querySelector(".walk-condition");
    const note = this.querySelector(".walk-note");
    const comments = this.querySelector(".walk-comments");
    for (const [key, name] of Object.entries(this.#schema.parts)) {
      part.add(new Option(name, key));
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.part = key;
      button.textContent = name.replace(/^(Left|Right) /, "").replace(" / tailgate", "").replace(" panel", "");
      button.onclick = () => this.selectPart(key);
      this.#buttons.set(key, button);
      car.append(button);
    }
    for (const [key, label] of Object.entries(this.#schema.conditions)) {
      condition.add(new Option(label, key));
    }
    part.onchange = () => this.selectPart(part.value);
    condition.onchange = () => this.update({ condition: condition.value, photo: null });
    note.oninput = () => this.update({ note: note.value });
    comments.oninput = () => { this.#report.comments = comments.value; };
    this.querySelector("figure button").onclick = () => {
      this.#preview = (this.#preview + 1) % this.#photos.length;
      this.showPhoto();
    };
  }

  selectPart(key) {
    this.#selected = key;
    this.showPart();
  }

  update(changes) {
    const key = this.#selected;
    this.#report.parts[key] = { condition: "not_visible", ...this.#report.parts[key], ...changes };
    this.showPart();
    this.renderSummary();
  }

  showReport() {
    this.querySelector(".walk-comments").value = this.#report.comments || "";
    const parts = this.#report.parts;
    this.#selected = Object.keys(this.#schema.parts).find(key =>
      parts[key] && !["clear", "not_visible", "not_applicable"].includes(parts[key].condition)
    ) || "front_bumper";
    this.showPart();
    this.renderSummary();
  }

  showPart() {
    const finding = this.#report.parts[this.#selected] || {};
    this.querySelector(".walk-part").value = this.#selected;
    this.querySelector(".walk-condition").value = finding.condition || "not_visible";
    this.querySelector(".walk-note").value = finding.note || "";
    this.#preview = finding.photo ? finding.photo - 1 : 0;
    this.showPhoto();
    for (const [key, button] of this.#buttons) {
      const status = this.#report.parts[key]?.condition || "not_visible";
      button.dataset.condition = status;
      button.setAttribute("aria-pressed", String(key === this.#selected));
      button.title = this.#schema.parts[key] + " · " + this.#schema.conditions[status];
      button.setAttribute("aria-label", button.title);
    }
  }

  showPhoto() {
    const figure = this.querySelector("figure");
    const url = this.#photos[this.#preview];
    figure.hidden = !url;
    if (url) {
      figure.querySelector("img").src = url;
      figure.querySelector("figcaption").textContent = "Photo " + (this.#preview + 1) + " of " + this.#photos.length;
      figure.querySelector("button").hidden = this.#photos.length < 2;
    }
  }

  renderSummary() {
    const summary = this.querySelector(".walk-summary");
    summary.replaceChildren();
    for (const [key, name] of Object.entries(this.#schema.parts)) {
      const finding = this.#report.parts[key];
      const row = document.createElement("button");
      row.type = "button";
      row.textContent = name + " · " + this.#schema.conditions[finding?.condition || "not_visible"];
      if (finding?.note) row.textContent += " — " + finding.note;
      row.onclick = () => {
        this.selectPart(key);
        this.querySelector(".walk-part").focus();
      };
      summary.append(row);
    }
  }
}

customElements.define("body-inspection", BodyInspection);
