local function output()
    local buffer = vim.fn.bufnr("LeetCode output")
    if buffer == -1 then
        return ""
    end
    return table.concat(vim.api.nvim_buf_get_lines(buffer, 0, -1, false), "\n")
end

local function wait_for_output(expected)
    local found = vim.wait(5000, function()
        return output():find(expected, 1, true) ~= nil
    end, 10)
    assert(found, ("Expected %q in output:\n%s"):format(expected, output()))
end

local function press(keys)
    vim.api.nvim_feedkeys(keys, "mx", false)
end

local function replace_and_save(text)
    vim.api.nvim_buf_set_lines(0, 0, -1, false, { text })
    vim.cmd.write()
end

local function check_workflow()
    local source = vim.fs.abspath(vim.fn.argv(0))
    wait_for_output("actual: baseline")
    assert(output():find("diagnostic from stderr", 1, true), output())
    assert(vim.api.nvim_buf_get_name(0) == source, "Output stole editor focus")
    local output_window = vim.fn.bufwinid("LeetCode output")
    assert(output_window ~= -1, "Output split is missing")
    assert(vim.api.nvim_win_get_position(output_window)[1] > 0, "Output should be below source")

    press(",t")
    assert(vim.api.nvim_buf_get_name(0) == source:gsub("%.ts$", ".test.ts"))
    replace_and_save("changed")
    wait_for_output("actual: changed")
    wait_for_output("Exit 7")
    press(",d")
    wait_for_output("-actual: baseline")
    wait_for_output("+actual: changed")
    press(",d")
    wait_for_output("actual: changed")
    assert(not output():find("+actual: changed", 1, true), output())

    press(",t")
    assert(vim.api.nvim_buf_get_name(0) == source)
    replace_and_save("slow")
    local started = vim.wait(5000, function()
        return vim.uv.fs_stat("slow-started") ~= nil
    end, 10)
    assert(started, "Saving the solution did not start a test run")

    vim.cmd.edit("src/python/p_0001_two_sum/p_0001_two_sum.py")
    wait_for_output("actual: python 1")
    vim.fn.writefile({}, "release-slow")
    local stale = vim.wait(300, function()
        return output():find("stale-result", 1, true) ~= nil
    end, 10)
    assert(not stale, "Output from the previous problem was shown after switching")

    for value = 2, 3 do
        -- The fake runner restores mtime before importing. Refresh Neovim's
        -- file metadata so the next write proceeds normally.
        vim.cmd.checktime()
        replace_and_save(("def value(): return %d"):format(value))
        wait_for_output(("actual: python %d"):format(value))
    end
end

local ok, error_message = xpcall(check_workflow, debug.traceback)
if not ok then
    vim.api.nvim_err_writeln(error_message)
    vim.cmd.cquit()
else
    vim.cmd.qa()
end
