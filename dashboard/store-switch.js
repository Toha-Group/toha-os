/* store-switch.js - one switch for the ways into the Store (2026-12-25).

   TOHA OS has no pack server of its own yet, so its Store page could only say that the list cannot be read. While
   `TohaStoreOff` is true nothing in the app leads there: no menu item, no Store button, no mascot shortcut, no advice
   to install a companion pack. The page itself stays (an installed pack is still managed there, from its own tool on
   the Tools page), and so does installing a plugin or a pack from a .zip file on the Tools page.

   The day the pack server exists: set it to false. The buttons are hidden by CSS (`html.store-off` in
   console.css), so the code that draws them is the same as before and a new base version merges without conflicts.
   Tests that load one file on their own never load this one, so they see the Store as shown. */
(function () {
  "use strict";
  window.TohaStoreOff = true;
  if (window.TohaStoreOff) document.documentElement.classList.add("store-off");
})();
