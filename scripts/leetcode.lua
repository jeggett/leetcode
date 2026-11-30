-- Loaded explicitly by "lc edit", after the user's normal Neovim config.
if vim.fn.has("nvim-0.12") == 0 then
    vim.notify("lc edit needs Neovim 0.12 or newer", vim.log.levels.ERROR)
    return
end
if vim.fn.exists("#LeetCodeEdit#BufEnter") == 1 then
    return
end

local api = vim.api
local script = vim.fn.fnamemodify(debug.getinfo(1, "S").source:sub(2), ":p")
local root = vim.fs.dirname(vim.fs.dirname(script))
-- Timestamp-based .pyc files can serve old code after same-size edits in one
-- second. Use an empty cache location and keep it empty throughout the session.
local python_cache = vim.fn.tempname()
local active, output, job

local function problem(path)
    local relative = vim.fs.relpath(root .. "/src", path) or ""
    local lang, stem, file = relative:match("^([^/]+)/(p_%d+_[^/]+)/([^/]+)$")
    if lang ~= "python" and lang ~= "typescript" then
        return
    end
    local python = lang == "python"
    local source = stem .. (python and ".py" or ".ts")
    local test = python and ("test_" .. stem .. ".py") or (stem .. ".test.ts")
    if file == source or file == test then
        local dir = vim.fs.dirname(path)
        return { source = dir .. "/" .. source, test = dir .. "/" .. test, label = lang .. "/" .. stem }
    end
end

local function render()
    if not output or not api.nvim_buf_is_valid(output) then
        return
    end
    local body = active.latest or ""
    if active.diff then
        body = vim.text.diff(active.previous, body, { ctxlen = 2 })
        if body == "" then
            body = "Identical output"
        end
    end
    local title = active.label .. (active.diff and "  |  Previous → latest" or "")
    if job then
        title = title .. (active.latest and "  |  Running… (last result below)" or "  |  Running…")
    end
    vim.bo[output].modifiable = true
    api.nvim_buf_set_lines(output, 0, -1, false, vim.split(title .. "\n" .. body, "\n", { plain = true }))
    vim.bo[output].syntax = active.diff and "diff" or ""
    vim.bo[output].modifiable = false
    vim.bo[output].modified = false
end

local function toggle_diff()
    if not active.previous then
        vim.notify("Save or rerun to compare two completed runs of this problem.")
        return
    end
    active.diff = not active.diff
    render()
end

local function show_output()
    if not output or not api.nvim_buf_is_valid(output) then
        output = api.nvim_create_buf(false, true)
        api.nvim_buf_set_name(output, "LeetCode output")
        vim.bo[output].bufhidden = "hide"
        vim.keymap.set("n", "<localleader>d", toggle_diff, { buffer = output, desc = "Compare test output" })
    end
    if vim.fn.bufwinid(output) == -1 then
        local win = api.nvim_open_win(output, false, {
            split = "below",
            height = math.max(3, math.floor(api.nvim_win_get_height(0) / 3)),
        })
        vim.wo[win].number = false
        vim.wo[win].relativenumber = false
        vim.wo[win].signcolumn = "no"
    end
end

local function run()
    if job then
        vim.fn.jobstop(job)
    end
    local args = { root .. "/bin/lc", "test", active.source, "--" }
    local env = { NO_COLOR = "1" }
    if vim.endswith(active.source, ".py") then
        vim.list_extend(args, { "-q", "-s" })
        env.PYTHONPYCACHEPREFIX = python_cache
        env.PYTHONDONTWRITEBYTECODE = "1"
    else
        vim.list_extend(args, { "--reporter=verbose", "--no-color" })
    end
    local stdout, stderr = {}, {}
    job = vim.fn.jobstart(args, {
        cwd = root,
        env = env,
        stdin = "null",
        stdout_buffered = true,
        stderr_buffered = true,
        on_stdout = function(_, data)
            stdout = data
        end,
        on_stderr = function(_, data)
            stderr = data
        end,
        on_exit = function(id, code)
            if job ~= id then
                return -- A newer save or problem already has a run.
            end
            job = nil
            local lines = { code == 0 and "OK  (Exit 0)" or ("Failed  (Exit %d)"):format(code) }
            local streams = code == 0 and { stdout, stderr } or { stderr, stdout }
            for _, stream in ipairs(streams) do
                if stream[#stream] == "" then
                    table.remove(stream)
                end
                vim.list_extend(lines, stream)
            end
            active.previous, active.latest = active.latest, table.concat(lines, "\n") .. "\n"
            render()
        end,
    })
    if job <= 0 then
        job = nil
        active.latest = "Could not start " .. args[1]
        active.diff = false
    end
    show_output()
    render()
end

local function enter(buf)
    local path = api.nvim_buf_get_name(buf)
    local target = problem(path)
    if not target then
        return
    end
    local function map(key, callback, desc)
        vim.keymap.set("n", "<localleader>" .. key, callback, { buffer = buf, desc = desc })
    end
    map("t", function()
        local other = path == target.source and target.test or target.source
        vim.cmd.edit(vim.fn.fnameescape(other))
    end, "Switch solution/test")
    map("r", function()
        if vim.bo.modified then
            vim.cmd.update() -- BufWritePost starts the run.
        else
            run()
        end
    end, "Run problem tests")
    map("d", toggle_diff, "Compare test output")
    if not active or active.source ~= target.source then
        active = target
        run()
    end
end

local group = api.nvim_create_augroup("LeetCodeEdit", { clear = true })
api.nvim_create_autocmd("BufEnter", {
    group = group,
    pattern = { "*.ts", "*.py" },
    callback = function(event)
        enter(event.buf)
    end,
})
api.nvim_create_autocmd("BufWritePost", {
    group = group,
    pattern = { "*.ts", "*.py" },
    callback = function(event)
        local path = api.nvim_buf_get_name(event.buf)
        if active and (path == active.source or path == active.test) then
            run()
        end
    end,
})
enter(api.nvim_get_current_buf())
