(function($) {
    "use strict";
    
    const sidebarElement = document.querySelector('.sidebar-right');
    
    if (sidebarElement) {
        const ps = new PerfectScrollbar(sidebarElement, {
            useBothWheelAxes: true,
            suppressScrollX: true,
        });
    }
    
})(jQuery);