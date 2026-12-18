"""Allow-list for editor HTML, shared by the sanitiser, its validator, and TinyMCE.

Kept free of Django and third-party imports so settings can import it.
"""

# What the TinyMCE editor may produce. Embeds (<iframe>) and anchor ids are
# deliberately absent.
ALLOWED_TAGS = {
    "a",
    "b",
    "blockquote",
    "br",
    "caption",
    "code",
    "col",
    "colgroup",
    "div",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "span",
    "strong",
    "sub",
    "sup",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
}
ALLOWED_ATTRIBUTES = {
    "*": {"style", "title"},
    "a": {"href", "target"},
    "img": {"src", "alt", "width", "height"},
    "ol": {"start", "type"},
    "table": {"border"},
    "col": {"span", "width"},
    "colgroup": {"span"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
}
# Inline styles TinyMCE writes for alignment, colour, indent, images and tables.
# Positioning properties are excluded so content can't be laid over the page.
ALLOWED_STYLE_PROPERTIES = {
    "background-color",
    "border",
    "border-collapse",
    "border-color",
    "border-style",
    "border-width",
    "color",
    "float",
    "height",
    "margin-left",
    "margin-right",
    "padding-left",
    "text-align",
    "text-decoration",
    "vertical-align",
    "width",
}
ALLOWED_URL_SCHEMES = {"http", "https", "mailto", "tel"}

# Removals editors are told about, because they lose visible content or were
# unsafe. Anything else that is removed (e.g. a class attribute or a font from
# text pasted from Word) is cosmetic and dropped silently.
REPORTED_TAGS = {
    "audio",
    "base",
    "button",
    "canvas",
    "embed",
    "form",
    "frame",
    "iframe",
    "input",
    "link",
    "math",
    "meta",
    "object",
    "script",
    "select",
    "style",
    "svg",
    "textarea",
    "video",
}
REPORTED_STYLE_PROPERTIES = {"position", "transform", "z-index"}
