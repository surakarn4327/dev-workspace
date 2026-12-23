import '@fontsource/chonburi/400.css';
import '@fontsource/mali/400.css';
import '@fontsource/mali/600.css';
import './ui/style.css';
import { applyCssVariables } from './render/palette.ts';
import { App } from './ui/app.ts';

applyCssVariables(document.documentElement);
// Canvas text does not trigger font loading by itself.
void Promise.all([document.fonts.load("16px 'Chonburi'", 'กA'), document.fonts.load("600 16px 'Mali'", 'กA')]);
new App().start();
