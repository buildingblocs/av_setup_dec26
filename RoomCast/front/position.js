for (const w of workspace.windowList()) {
    if (w.caption.startsWith('OBS ') && w.caption.includes('Profile: RoomCast') && !w.fullScreen) {
        const screen=workspace.screens.find(s=>s.name==='eDP-1');
        if(screen && w.output.name !== screen.name) {
            workspace.sendClientToScreen(w,screen);
            w.frameGeometry={x:55,y:32,width:Math.min(1460,screen.geometry.width-90),height:Math.min(910,screen.geometry.height-90)};
            workspace.activeWindow=w;
        }
    }
}
