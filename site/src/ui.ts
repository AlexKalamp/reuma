/** A row of buttons of which one is on. Without JavaScript the row stays hidden. */
export function choices(box: HTMLElement, show: (name: string) => void): void {
  const buttons = [...box.querySelectorAll<HTMLButtonElement>("[data-show]")];
  box.querySelector<HTMLElement>(".choices")!.hidden = false;
  const choose = (chosen: HTMLButtonElement) => {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button === chosen));
    show(chosen.dataset.show!);
  };
  for (const button of buttons) button.onclick = () => choose(button);
  choose(buttons.find((b) => b.getAttribute("aria-pressed") === "true") ?? buttons[0]!);
}

export function make(tag: string, name: string, parent: HTMLElement): HTMLElement {
  const element = document.createElement(tag);
  if (name) element.className = name;
  parent.append(element);
  return element;
}
