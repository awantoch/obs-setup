-- Keep a reserve on the recording volume so OBS can close files cleanly.
obs = obslua
local reserve_gib = 2
local stopping = false
local GiB = 1024 * 1024 * 1024

function script_description()
    return "Stops recording cleanly before free recording-disk space falls below the reserve. " ..
           "Default: 2 GiB. Check Tools > Scripts > Script Log for low-space messages."
end

function script_defaults(settings)
    obs.obs_data_set_default_int(settings, "reserve_gib", 2)
end

function script_properties()
    local props = obs.obs_properties_create()
    obs.obs_properties_add_int(props, "reserve_gib", "Free space reserve (GiB)", 1, 1024, 1)
    return props
end

function script_update(settings)
    reserve_gib = math.max(1, obs.obs_data_get_int(settings, "reserve_gib"))
end

function check_space()
    if not obs.obs_frontend_recording_active() then
        stopping = false
        return
    end
    if stopping then return end
    local config = obs.obs_frontend_get_profile_config()
    local mode = obs.config_get_string(config, "Output", "Mode")
    local section = mode == "Advanced" and "AdvOut" or "SimpleOutput"
    local key = mode == "Advanced" and "RecFilePath" or "FilePath"
    local path = obs.config_get_string(config, section, key)
    if not path or path == "" then return end
    local available = tonumber(obs.os_get_free_disk_space(path))
    if not available or available < 0 then return end
    if available < reserve_gib * GiB then
        stopping = true
        obs.script_log(obs.LOG_WARNING, string.format(
            "LOW DISK SPACE: stopping recording cleanly with %.2f GiB free (reserve %d GiB). " ..
            "Free space or choose another recording drive before recording again.", available / GiB, reserve_gib))
        obs.obs_frontend_recording_stop()
    end
end

function script_load(settings)
    script_update(settings)
    obs.timer_add(check_space, 2000)
    obs.script_log(obs.LOG_INFO, "Recording disk-space guard enabled; reserve " .. reserve_gib .. " GiB")
end

function script_unload()
    obs.timer_remove(check_space)
end
