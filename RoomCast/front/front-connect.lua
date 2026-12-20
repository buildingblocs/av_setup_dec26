-- Handles one-off requests from this RoomCast session, such as reopening the
-- capture card after it's been unplugged. It adds no hotkeys and never changes scenes.
local obs = obslua
local path = (os.getenv("XDG_RUNTIME_DIR") or "") .. "/app/com.obsproject.Studio/roomcast-connect"
local last = ""
local function log(msg)
    obs.script_log(obs.LOG_INFO, "[RoomCast] " .. msg)
end
local function apply(op)
    if op == "check" then
        log("Display helper ready. Projector API " .. type(obs.obs_frontend_open_projector))
        return
    end
    if op == "video-in" then
        -- A replug can leave V4L2 polling the deleted device. Changing the
        -- path forces a reopen. Both names resolve to the same fixed card.
        local source = obs.obs_get_source_by_name("Capture card video")
        if not source then return end
        local target = "/dev/v4l/by-id/usb-MACROSILICON_Hagibis_CARD_ID-video-index0"
        local temp = "/dev/v4l/by-id/./usb-MACROSILICON_Hagibis_CARD_ID-video-index0"
        local function update_if_match(s, current, replacement)
            local cfg = obs.obs_source_get_settings(s)
            local matches = obs.obs_data_get_string(cfg, "device_id") == current
            obs.obs_data_release(cfg)
            if matches then
                local change = obs.obs_data_create()
                obs.obs_data_set_string(change, "device_id", replacement)
                obs.obs_source_update(s, change)
                obs.obs_data_release(change)
            end
            return matches
        end
        if update_if_match(source, target, temp) then
            local function restore_path()
                obs.timer_remove(restore_path)
                if obs.obs_frontend_get_current_scene_collection() ~= "RoomCast" then return end
                local s = obs.obs_get_source_by_name("Capture card video")
                if s then
                    if update_if_match(s, temp, target) then log("Restored the capture card video path") end
                    obs.obs_source_release(s)
                end
            end
            obs.timer_add(restore_path, 650)
        else
            update_if_match(source, temp, target)
        end
        obs.obs_source_release(source)
        return
    end
    if op == "external-1" then
        obs.obs_frontend_open_projector("Preview", 1, "", "")
        log("Requested a fullscreen preview on the second display")
        return
    end
    if op ~= "mic-in" and op ~= "mic-out" and op ~= "hdmi-in" then return end
    local mic = op ~= "hdmi-in"
    local s = obs.obs_get_source_by_name(mic and "USB mic" or "HDMI audio")
    if not s then return end
    if mic then obs.obs_source_set_muted(s, true) end
    if op ~= "mic-out" then
        local cfg = obs.obs_source_get_settings(s)
        local target = obs.obs_data_get_string(cfg, "device_id")
        if (mic and target == "alsa_input.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.mono-fallback")
              or (not mic and string.find(target,"alsa_input.usb-MACROSILICON_Hagibis_",1,true)==1) then
            local change = obs.obs_data_create()
            obs.obs_data_set_string(change, "device_id", "roomcast_device_offline")
            obs.obs_source_update(s, change)
            obs.obs_data_release(change)
            local function reconnect()
                obs.timer_remove(reconnect)
                local source = obs.obs_get_source_by_name(mic and "USB mic" or "HDMI audio")
                if source then
                    local props = obs.obs_data_create()
                    obs.obs_data_set_string(props, "device_id", target)
                    obs.obs_source_update(source, props)
                    obs.obs_data_release(props)
                    obs.obs_source_release(source)
                    log("Reconnected " .. target)
                end
            end
            obs.timer_add(reconnect, 240)
        end
        obs.obs_data_release(cfg)
    end
    obs.obs_source_release(s)
end
local function tick()
    local f = io.open(path, "r")
    if not f then return end
    local line = f:read("*l")
    f:close()
    if not line or line == last then return end
    last = line
    local op = line:match("^%d+ ([%a%d%-]+)$")
    if op and obs.obs_frontend_get_current_scene_collection()=="RoomCast" then
        apply(op)
        local ack = io.open(path..".ack", "w")
        if ack then ack:write(line.."\n"); ack:close() end
    end
end
function script_description()
    return "RoomCast · Connect a second display and refresh matching capture devices. The USB mic starts muted."
end
function script_load(settings)
    local old = io.open(path,"r")
    if old then last=old:read("*l") or ""; old:close() end
    obs.timer_add(tick,350)
    log("Waiting for the Dell hardware")
end
function script_unload() obs.timer_remove(tick) end
