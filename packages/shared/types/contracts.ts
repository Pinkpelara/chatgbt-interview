export interface InterviewSessionConfig {
  id: string;
  applicationId: string;
  stage: 'phone_screen' | 'first_round' | 'panel' | 'final_round' | 'case' | 'stress';
  intensity: 'warmup' | 'standard' | 'high_pressure';
  targetDurationMin: number;
  characters: CharacterSpec[];
}

export interface CharacterSpec {
  character_id: string;
  archetype: string;
  name: string;
  title: string;
  voice_id: string;
  portrait_url?: string;
}
