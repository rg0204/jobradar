import React from 'react';
import {Composition} from 'remotion';
import '@fontsource/poppins/500.css';
import '@fontsource/poppins/700.css';
import '@fontsource/poppins/800.css';
import '@fontsource/poppins/900.css';
import {Reel} from './Reel';
import {TOTAL, FPS} from './timeline';
export const Root = () => <Composition id="Reel" component={Reel} durationInFrames={TOTAL} fps={FPS} width={1080} height={1920} />;
