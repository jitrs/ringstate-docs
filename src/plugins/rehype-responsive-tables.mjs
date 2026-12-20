/**
 * Lightweight rehype plugin that wraps every Markdown <table> in a scrollable
 * container so mobile browsers can scroll wide tables with sticky first columns
 * and pure-CSS edge scroll shadows without breaking native table layout.
 */
export default function rehypeResponsiveTables() {
  return (tree) => {
    wrapTables(tree);
  };
}

function wrapTables(node) {
  if (!node || !Array.isArray(node.children)) return;

  for (let i = 0; i < node.children.length; i += 1) {
    const child = node.children[i];
    if (!child || child.type !== "element") continue;

    if (
      child.tagName === "table" &&
      !(
        node.type === "element" &&
        node.tagName === "div" &&
        Array.isArray(node.properties?.className) &&
        node.properties.className.includes("rs-table-wrap")
      )
    ) {
      node.children[i] = {
        type: "element",
        tagName: "div",
        properties: {
          className: ["rs-table-wrap"],
          tabIndex: 0,
        },
        children: [child],
      };
    } else {
      wrapTables(child);
    }
  }
}
