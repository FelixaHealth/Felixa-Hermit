// What the About window shows about the result that is on the page: the "Please keep in mind" lines and the notes under the results. results.js sets them each time it draws the results; ui.js reads them when About opens.
export const about = { principles: [], notes: [] };
export function setAbout(principles, notes) { about.principles = Array.isArray(principles) ? principles : []; about.notes = Array.isArray(notes) ? notes : []; }
