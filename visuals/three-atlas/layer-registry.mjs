export class LayerRegistry {
  #factories = new Map();

  register(kind, factory) {
    if (typeof kind !== "string" || !/^[a-z][a-z0-9-]{1,47}$/.test(kind)) {
      throw new TypeError("Layer kind must be a lowercase kebab-case name");
    }
    if (this.#factories.has(kind)) throw new Error("Layer kind already registered: " + kind);
    if (typeof factory !== "function") throw new TypeError("Layer factory must be a function");
    this.#factories.set(kind, factory);
    return this;
  }

  create(layer, context) {
    const factory = this.#factories.get(layer.kind);
    if (!factory) throw new Error("No Three Atlas layer factory registered for: " + layer.kind);
    const instance = factory(layer, context);
    if (!instance || !instance.object || typeof instance.update !== "function") {
      throw new TypeError("Layer " + layer.kind + " must return {object, update}");
    }
    return instance;
  }

  kinds() {
    return [...this.#factories.keys()];
  }
}
