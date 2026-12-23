-- md2tex.lua -- pandoc Lua filter for the note-completion PDF pass.
--
-- Input is markdown that compile_pdf.sh has already preprocessed:
--   * Obsidian "> [!type] ..." callout blockquotes were rewritten into fenced
--     divs of the form
--     ::: {.callout-box callouttype="type" callouttitle=".." calloutid="id"}
--     so block boundaries and the owning item id survive parsing.
--   * "^block-id" markers were dropped and "[[...]]" wikilinks were rewritten
--     into bracketed spans `[text]{.xref target="id" xrefprefix="def"}`.
--
-- This filter then:
--   1. Converts each .callout-box div into a numbered tcolorbox theorem
--      environment (<type>box) using the callout id as its label, or into the
--      unnumbered prereq/lookahead box.
--   2. Converts .xref spans into \hyperref links to those labels.
--   3. Wraps tagged display math ($$..\tag{..}..$$) in an equation environment,
--      which amsmath requires for \tag.
--   4. Styles a leading "Proof." in navy bold.
--   5. Converts fenced "```latex" code blocks into inline LaTeX pictures.

local TYPES = {
  axiom = true, definition = true, theorem = true,
  lemma = true, proof = true, example = true,
  counterexample = true, exercise = true, solution = true, remark = true,
  prereq = true, lookahead = true,
}

-- 'proof' is deliberately unnumbered: it renders through the plain
-- \begin{proof}...\end{proof} environment, visually separate from the
-- numbered statement box it follows.
local NUMBERED = {
  axiom = true, definition = true, theorem = true,
  lemma = true, example = true, counterexample = true,
  exercise = true, solution = true, remark = true,
}

local LABELS = {
  axiom = "Axiom", definition = "Definition", theorem = "Theorem",
  lemma = "Lemma", proof = "Proof", example = "Example",
  counterexample = "Counterexample",
  exercise = "Exercise", solution = "Solution",
  remark = "Remark",
}

-- Escape LaTeX special characters in the TEXT segments of a title, but leave
-- "$...$" math segments untouched so titles like "The $L^1$-norm" work.
local function escape_text(s)
  s = s:gsub("\\", "\\textbackslash{}")
  s = s:gsub("([{}#%%&_])", "\\%1")
  s = s:gsub("%^", "\\^{}")
  s = s:gsub("~", "\\textasciitilde{}")
  return s
end

local function escape_title(s)
  local out, start, in_math = {}, 1, false
  while true do
    local a = s:find("%$", start)
    local chunk = s:sub(start, a and (a - 1) or #s)
    if not a then
      out[#out + 1] = in_math and ("$" .. chunk) or escape_text(chunk)
      break
    end
    if in_math then out[#out + 1] = "$" .. chunk .. "$"
    else out[#out + 1] = escape_text(chunk) end
    in_math = not in_math
    start = a + 1
  end
  return table.concat(out)
end

local function to_latex(blocks)
  return pandoc.write(pandoc.Pandoc(blocks), "latex")
end

function Div(d)
  local cls = d.classes and d.classes[1]
  if cls ~= "callout-box" then return nil end
  local ctype = d.attributes["callouttype"] or ""
  if not TYPES[ctype] then return nil end

  local extra = d.attributes["callouttitle"] or ""
  local body = to_latex(d.content)

  if not NUMBERED[ctype] then
    -- prereq / lookahead: the box title is fixed in the environment.
    return pandoc.RawBlock("latex",
      "\\begin{" .. ctype .. "}\n" .. body .. "\n\\end{" .. ctype .. "}")
  end

  local cid = d.attributes["calloutid"] or ""
  if cid ~= "" then
    local raw = "\\begin{" .. ctype .. "box}{" ..
                escape_title(extra) .. "}{" ..
                cid .. "}\n" .. body .. "\n\\end{" .. ctype .. "box}"
    return pandoc.RawBlock("latex", raw)
  end

  -- No item id (should not happen for a manifest-backed chapter): fall back to
  -- an unnumbered box so the compile still succeeds.
  local title = LABELS[ctype]
  if extra ~= "" then title = title .. ": " .. extra end
  local raw = "\\begin{tcolorbox}[colback=black!4,colframe=black!45," ..
              "fonttitle=\\bfseries,title={" .. escape_title(title) .. "}]\n" ..
              body .. "\n\\end{tcolorbox}"
  return pandoc.RawBlock("latex", raw)
end

function Span(el)
  if not el.classes:includes("xref") then return nil end
  local tid = el.attributes["target"]
  if not tid then return nil end
  local chapter = el.attributes["xrefchapter"]
  local inner = pandoc.write(pandoc.Pandoc({ pandoc.Plain(el.content) }), "latex")
  inner = inner:gsub("%s+$", "")
  if chapter and chapter ~= "" then
    -- External chapter: no target in this standalone PDF, so the link cannot
    -- be clickable. Render it in the link colour (and note the source chapter)
    -- so the continuity reference survives instead of vanishing into plain
    -- text.
    return pandoc.RawInline("latex",
      "\\textcolor{navy}{" .. inner .. "}")
  end
  local prefix = el.attributes["xrefprefix"] or ""
  local label = prefix ~= "" and (prefix .. ":" .. tid) or tid
  return pandoc.RawInline("latex", "\\hyperref[" .. label .. "]{" .. inner .. "}")
end

local function tagged_display_math(el)
  if #el.content == 1 and el.content[1].t == "Math"
     and el.content[1].mathtype == "DisplayMath" then
    local txt = el.content[1].text
    if txt:find("\\tag", 1, true) and not txt:match("\\begin%s*{") then
      return pandoc.RawBlock("latex",
        "\\begin{equation}" .. txt .. "\\end{equation}")
    end
  end
  return nil
end

function Para(el)
  local raw = tagged_display_math(el)
  if raw then return raw end
  local first = el.content[1]
  if first and first.t == "Strong" then
    local c = first.content
    if #c == 1 and c[1].t == "Str" and c[1].text == "Proof." then
      el.content[1] = pandoc.RawInline("latex", "\\textbf{\\color{navy}Proof.}")
      return el
    end
  end
  return nil
end

function Plain(el)
  return tagged_display_math(el)
end

local function strip_standalone(content)
  local a = content:find("\\begin{document}", 1, true)
  if a then
    local e = content:find("\\end{document}", a, true)
    if e then
      return content:sub(a + #"\\begin{document}", e - 1)
    end
  end
  return content
end

function CodeBlock(cb)
  local info = cb.classes and cb.classes[1] or ""
  if info ~= "latex" then return nil end
  local raw = "\\begin{center}\n\\adjustbox{max width=\\linewidth}{%\n" ..
              strip_standalone(cb.text) .. "\n}\n\\end{center}"
  return pandoc.RawBlock("latex", raw)
end
