import React from 'react';
import {ThemeName} from '../types';
import {BreakingNewsStudio} from './BreakingNewsStudio';
import {DataTelemetryStudio} from './DataTelemetryStudio';
import {EditorialDeskLight} from './EditorialDeskLight';
import {GlassNewsroomDepth} from './GlassNewsroomDepth';
import {AuroraStudio} from './AuroraStudio';
import {OrbitStudio} from './OrbitStudio';
import {BlueprintStudio} from './BlueprintStudio';
import {ChalkboardStudio} from './ChalkboardStudio';
import {DataMapStudio} from './DataMapStudio';
import {CivicWavesStudio} from './CivicWavesStudio';
import {NoirSearchlightStudio} from './NoirSearchlightStudio';
import {SkyWeatherStudio} from './SkyWeatherStudio';
import {SpeedStripesStudio} from './SpeedStripesStudio';
import {MarketLinesStudio} from './MarketLinesStudio';
import {PulseCareStudio} from './PulseCareStudio';
import {PrimeGridStudio} from './PrimeGridStudio';
import {TickerStreamStudio, PaperCutStudio, CityGridStudio, PrismBeamsStudio} from './ReelExtras';
import {NotebookStudio, TimelineRailStudio, MindMapStudio, StarfieldStudio} from './ExplainerExtras';
import {ArcadeGridStudio, ConfettiStudio, SpotlightStageStudio, BuzzerRingsStudio} from './QuizExtras';
import {ControlRoomStudio} from './ControlRoomStudio';
import {PrintEditionStudio} from './PrintEditionStudio';
import {GlobeArcsStudio} from './GlobeArcsStudio';
import {SwissGridStudio, NeonTubesStudio, TelestratorStudio, OscilloscopeStudio, IsometricBlocksStudio, NewsreelGrainStudio} from './NewStudios';
import {FieldRowsStudio} from './FieldRowsStudio';
import {DawnBroadcastStudio} from './DawnBroadcastStudio';

/** story.json's visual_theme selects which studio motion background is rendered. */
export const STUDIOS: Record<ThemeName, React.FC> = {
  PrimeGridStudio,
  BreakingNewsStudio,
  EditorialDeskLight,
  DataTelemetryStudio,
  GlassNewsroomDepth,
  ChalkboardStudio,
  BlueprintStudio,
  DataMapStudio,
  AuroraStudio,
  OrbitStudio,
  CivicWavesStudio,
  NoirSearchlightStudio,
  SkyWeatherStudio,
  SpeedStripesStudio,
  MarketLinesStudio,
  PulseCareStudio,
  ControlRoomStudio,
  PrintEditionStudio,
  GlobeArcsStudio,
  DawnBroadcastStudio,
  TickerStreamStudio,
  PaperCutStudio,
  CityGridStudio,
  PrismBeamsStudio,
  NotebookStudio,
  TimelineRailStudio,
  MindMapStudio,
  StarfieldStudio,
  ArcadeGridStudio,
  ConfettiStudio,
  SpotlightStageStudio,
  BuzzerRingsStudio,
  SwissGridStudio,
  NeonTubesStudio,
  TelestratorStudio,
  FieldRowsStudio,
  OscilloscopeStudio,
  IsometricBlocksStudio,
  NewsreelGrainStudio,
};

export const getStudio = (theme: string): React.FC =>
  (STUDIOS as Record<string, React.FC>)[theme] ?? PrimeGridStudio;
