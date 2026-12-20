from pathlib import Path
from ctypes import *
lib=CDLL('libluajit-5.1.so.2')
lib.luaL_newstate.restype=c_void_p
lua=c_void_p(lib.luaL_newstate())
lib.luaL_openlibs(lua)
lib.lua_tolstring.restype=c_char_p
for body in [b"""
local target='/dev/v4l/by-id/usb-MACROSILICON_Hagibis_CARD_ID-video-index0'
local device=target
local calls=0
local queued=nil
local s={}
obslua={
obs_get_source_by_name=function(name) assert(name=='Capture card video') return s end,
obs_source_get_settings=function() return {device_id=device} end,
obs_data_get_string=function(data,id) return data[id] end,
obs_data_create=function() return {} end,
obs_data_set_string=function(d,k,v) d[k]=v end,
obs_source_update=function(o,d) assert(o==s) device=d.device_id calls=calls+1 end,
obs_source_release=function() end, obs_data_release=function() end,
obs_frontend_get_current_scene_collection=function() return 'RoomCast' end,
script_log=function() end,
timer_add=function(f,t) queued=f end, timer_remove=function(f) assert(f==queued) queued=nil end}
""" + (Path(__file__).resolve().parents[1]/'front/front-connect.lua').read_bytes()+b"""
apply('video-in')
assert(calls==1 and device~=target and queued)
queued()
assert(calls==2 and device==target and queued==nil)
device='/dev/other-device'
apply('video-in')
assert(calls==2 and device=='/dev/other-device' and queued==nil)
device=target
apply('video-in')
device='/dev/replaced-by-user'
queued()
assert(calls==3 and device=='/dev/replaced-by-user')
"""]:
 r=lib.luaL_loadstring(lua,c_char_p(body)) or lib.lua_pcall(lua,0,0,0)
 if r: raise RuntimeError(lib.lua_tolstring(lua,-1,None))
 print('LuaJIT test passed. Fixed path, restore, alternate source and changed selection.')
lib.lua_close(lua)
