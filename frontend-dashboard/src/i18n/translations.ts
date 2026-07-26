// The canonical (English) dictionary — every other locale's shape is
// checked against this one via `satisfies`, so a missing translation key
// is a compile-time error, not a silent runtime fallback to English.
export const en = {
  'nav.primary': 'Primary',
  'nav.home': 'Home',
  'nav.conversation': 'Conversation',
  'nav.settings': 'Settings',
  'nav.fallbackToggle': 'Manual navigation (fallback)',

  'appShell.skipToContent': 'Skip to content',

  'health.title': 'Backend connection',
  'health.checkingSrOnly': 'Checking backend health…',
  'health.ok': '{{appName}} backend is {{status}} ({{environment}})',
  'health.error': 'Could not reach the backend. Is it running?',

  'dashboard.weather.title': 'Weather',
  'dashboard.weather.description': 'Local weather at a glance.',
  'dashboard.reminders.title': 'Reminders',
  'dashboard.reminders.formTitleLabel': 'Reminder title',
  'dashboard.reminders.titlePlaceholder': 'What do you want to be reminded of?',
  'dashboard.reminders.remindAtLabel': 'Remind me at',
  'dashboard.reminders.editTitleLabel': 'Edit reminder title',
  'dashboard.reminders.editRemindAtLabel': 'Edit reminder time',
  'dashboard.reminders.add': 'Add',
  'dashboard.reminders.empty': 'No upcoming reminders.',
  'dashboard.reminders.loadError': 'Could not load reminders.',
  'dashboard.reminders.markComplete': "Mark '{{title}}' as complete",
  'dashboard.reminders.edit': "Edit '{{title}}'",
  'dashboard.reminders.delete': "Delete '{{title}}'",
  'dashboard.reminders.cancel': 'Cancel',
  'dashboard.reminders.notified': 'Notified',
  'dashboard.alarms.title': 'Alarms',
  'dashboard.alarms.formLabelLabel': 'Alarm label',
  'dashboard.alarms.labelPlaceholder': 'What is this alarm for?',
  'dashboard.alarms.timeLabel': 'Alarm time',
  'dashboard.alarms.editLabelLabel': 'Edit alarm label',
  'dashboard.alarms.editTimeLabel': 'Edit alarm time',
  'dashboard.alarms.add': 'Add',
  'dashboard.alarms.empty': 'No alarms set.',
  'dashboard.alarms.loadError': 'Could not load alarms.',
  'dashboard.alarms.selectAtLeastOneDay': 'Select at least one day.',
  'dashboard.alarms.toggleEnabled': "Toggle '{{label}}'",
  'dashboard.alarms.edit': "Edit '{{label}}'",
  'dashboard.alarms.delete': "Delete '{{label}}'",
  'dashboard.alarms.cancel': 'Cancel',
  'dashboard.alarms.day.monday.short': 'Mon',
  'dashboard.alarms.day.monday.full': 'Monday',
  'dashboard.alarms.day.tuesday.short': 'Tue',
  'dashboard.alarms.day.tuesday.full': 'Tuesday',
  'dashboard.alarms.day.wednesday.short': 'Wed',
  'dashboard.alarms.day.wednesday.full': 'Wednesday',
  'dashboard.alarms.day.thursday.short': 'Thu',
  'dashboard.alarms.day.thursday.full': 'Thursday',
  'dashboard.alarms.day.friday.short': 'Fri',
  'dashboard.alarms.day.friday.full': 'Friday',
  'dashboard.alarms.day.saturday.short': 'Sat',
  'dashboard.alarms.day.saturday.full': 'Saturday',
  'dashboard.alarms.day.sunday.short': 'Sun',
  'dashboard.alarms.day.sunday.full': 'Sunday',
  'dashboard.todo.title': 'To-do',
  'dashboard.todo.description': 'Your to-do list.',
  'dashboard.shopping.title': 'Shopping list',
  'dashboard.shopping.description': 'A shared shopping list.',
  'dashboard.comingSoon': 'Coming soon',
  'dashboard.assistantReady': '{{appName}} is ready — say "{{wakeWord}}"',
  'dashboard.assistantPushToTalkOnly': 'Push-to-talk only — wake word is off',
  'dashboard.nowPlaying.title': 'Now Playing',
  'dashboard.nowPlaying.placeholderTrack': 'Nothing playing yet',
  'dashboard.nowPlaying.placeholderSub': 'Open the media view to connect a player.',
  'dashboard.nowPlaying.open': 'Open media view',
  'dashboard.quickActions.title': 'Quick Actions',
  'dashboard.quickActions.hint1': '"Play the news"',
  'dashboard.quickActions.hint2': '"Dim the lights" · "Set a timer"',
  'dashboard.photoFrame.title': 'Photo Frame',
  'dashboard.photoFrame.rotating': 'Rotating memories',
  'dashboard.photoFrame.voiceHint': 'Say "show more photos"',
  'dashboard.photoFrame.expand': 'Expand photo frame',
  'dashboard.search.title': 'Search',
  'dashboard.search.placeholder': 'Search the web…',
  'dashboard.search.submit': 'Search',
  'dashboard.search.loadingSrOnly': 'Searching…',
  'dashboard.search.unavailable':
    "Web search isn't configured for this assistant yet — ask an administrator to set SEARCH_PROVIDER_URL.",
  'dashboard.search.error': 'Something went wrong. Try again.',
  'dashboard.search.noResults': 'No results for "{{query}}".',

  'common.save': 'Save',
  'common.saved': 'Saved.',
  'common.backToHome': 'Back to Home',
  'common.enabled': 'Enabled',
  'common.disabled': 'Disabled',
  'common.theme.system': 'Match system',
  'common.theme.light': 'Light',
  'common.theme.dark': 'Dark',

  'settings.title': 'Settings',
  'settings.subtitle': 'Adjustable by voice — "{{wakeWord}}, change my voice to warm"',
  'settings.loadingSrOnly': 'Loading settings…',
  'settings.loadError': 'Could not load settings. Is the backend running?',
  'settings.saveError': 'Could not save settings.',
  'settings.runSetupAgain': 'Run setup again',
  'settings.assistantName.label': 'Assistant name',
  'settings.assistantName.description':
    'Shown throughout the app and used in voice/greeting features.',
  'settings.theme.label': 'Theme',
  'settings.theme.description':
    "The default for a browser that hasn't chosen light or dark itself yet.",
  'settings.voiceHeading': 'Voice',
  'settings.wakeWord.label': 'Wake word',
  'settings.wakeWord.description': 'Which pretrained wake word the assistant listens for.',
  'settings.wakeWord.heyJarvis': 'Hey Jarvis',
  'settings.wakeWord.heyMycroft': 'Hey Mycroft',
  'settings.wakeWord.alexa': 'Alexa',
  'settings.wakeWord.heyRhasspy': 'Hey Rhasspy',
  'settings.sensitivity.label': 'Wake word sensitivity',
  'settings.sensitivity.description':
    'Higher catches more wake words, but risks more false triggers.',
  'settings.listeningMode.label': 'Listening mode',
  'settings.listeningMode.description':
    'Always listening reacts to the wake word on its own; push-to-talk only reacts when you press the button.',
  'settings.listeningMode.always': 'Always listening',
  'settings.listeningMode.pushToTalk': 'Push-to-talk only',
  'settings.stt.label': 'Speech-to-text',
  'settings.stt.description':
    'Turns your speech into text after a wake. Push-to-talk (above) always works regardless.',
  'settings.sttModel.label': 'Speech-to-text model',
  'settings.sttModel.description':
    'Larger models are more accurate but need more RAM and time — see docs/architecture/07_DEPLOYMENT.md.',
  'settings.sttModel.tinyEn': 'Tiny (English only) — fastest, recommended for Raspberry Pi',
  'settings.sttModel.tiny': 'Tiny (multilingual)',
  'settings.sttModel.baseEn': 'Base (English only)',
  'settings.sttModel.base': 'Base (multilingual)',
  'settings.sttModel.smallEn': 'Small (English only) — needs more RAM',
  'settings.sttModel.small': 'Small (multilingual) — needs more RAM',
  'settings.language.label': 'Speech-to-text language',
  'settings.language.description':
    "A BCP-47-style tag, e.g. 'en' or 'en-US' — also sets the dashboard's display language.",
  'settings.tts.label': 'Text-to-speech',
  'settings.tts.description': 'Speaks responses back out loud.',
  'settings.ttsVoice.label': 'Text-to-speech voice',
  'settings.ttsVoice.description':
    "A Piper voice name, e.g. 'en_US-lessac-low' — browse voices at huggingface.co/rhasspy/piper-voices.",
  'settings.ttsVoice.recommended': 'Recommended for this language: {{voices}}.',

  'settings.appearanceHeading': 'Appearance',
  'settings.colorTheme.label': 'Color theme',
  'settings.colorTheme.description': 'Accent colors used across the voice-first screens.',
  'settings.colorTheme.auroraViolet': 'Aurora Violet',
  'settings.colorTheme.sunsetAmber': 'Sunset Amber',
  'settings.colorTheme.emeraldOcean': 'Emerald Ocean',
  'settings.colorTheme.roseNebula': 'Rose Nebula',
  'settings.colorTheme.cyberLime': 'Cyber Lime',
  'settings.colorTheme.midnightSapphire': 'Midnight Sapphire',
  'settings.glowIntensity.label': 'Glow intensity',
  'settings.glowIntensity.description': 'How strong the glow/border highlighting looks.',
  'settings.glowIntensity.subtle': 'Subtle',
  'settings.glowIntensity.balanced': 'Balanced',
  'settings.glowIntensity.neon': 'Neon',
  'settings.motionEnergy.label': 'Motion energy',
  'settings.motionEnergy.description': 'How fast animations move — turn down for a calmer display.',
  'settings.motionEnergy.calm': 'Calm',
  'settings.motionEnergy.dynamic': 'Dynamic',
  'settings.photoFrame.label': 'Photo Frame panel',
  'settings.photoFrame.description': 'Show the rotating photo panel on the dashboard.',

  'onboarding.title': 'Assistant Setup',
  'onboarding.loadingSrOnly': 'Loading current settings…',
  'onboarding.loadError': 'Could not load current settings. Is the backend running?',
  'onboarding.name.stepLabel': 'Step 1 of 3 — Name Your Assistant',
  'onboarding.nameLabel': 'What should we call your assistant?',
  'onboarding.nameDescription': 'Used throughout the app and in voice/greeting features.',
  'onboarding.themeDescription': 'You can switch light/dark anytime from Settings.',
  'onboarding.saveError': 'Could not save your settings. Try again.',
  'onboarding.getStarted': 'Get started',
  'onboarding.skip': 'Skip for now',
  'onboarding.continue': 'Continue',
  'onboarding.back': 'Back',
  'onboarding.wakeWord.stepLabel': 'Step 2 of 3 — Wake Word Setup',
  'onboarding.wakeWord.instruction': 'Say "{{wakeWord}}" three times so I learn your voice',
  'onboarding.wakeWord.hint': 'No typing needed — just speak when prompted.',
  'onboarding.wakeWord.simulate': 'Simulate a detection (demo)',
  'onboarding.wakeWord.detected': 'Heard it! ({{count}}/3)',
  'onboarding.appearance.stepLabel': 'Step 3 of 3 — Make It Yours',
  'onboarding.appearance.heading': 'Make it yours',
  'onboarding.appearance.intro':
    'Pick a look for the voice-first screens — you can change this anytime from Settings.',

  'notFound.title': 'Page not found',
  'notFound.description': "The page you're looking for doesn't exist or has moved.",
  'error.title': 'Something went wrong',
  'error.genericDescription': 'An unexpected error occurred. Try reloading the page.',

  'conversation.title': 'Conversation',
  'conversation.pushToTalk': 'Push to talk',
  'conversation.listeningInProgress': 'Listening in progress…',
  'conversation.startListening': 'Start listening',
  'conversation.sttUnavailable':
    "Speech-to-text isn't available on this server{{reasonSuffix}} — transcripts won't appear, but wake events will still show below.",
  'conversation.ttsUnavailable':
    "Spoken responses aren't available right now — transcripts will still appear as text.",
  'conversation.empty': 'Nothing said yet — press "Push to talk" or say the wake word to start.',
  'conversation.youSaid': 'You said:',
  'conversation.assistantSaid': 'Assistant said:',
  'conversation.status.connecting': 'Connecting…',
  'conversation.status.connectingToPipeline': 'Connecting to the voice pipeline…',
  'conversation.status.ready': 'Ready.',
  'conversation.status.disconnectedReconnecting':
    'Disconnected from the voice pipeline. Reconnecting…',
  'conversation.status.listening': 'Listening for your request.',
  'conversation.status.heardThinking': 'Heard: {{text}}. Thinking.',
  'conversation.status.speaking': 'Speaking: {{text}}',
  'conversation.status.speakUnavailable':
    'Transcribed, but a spoken reply is not available right now.',
  'conversation.status.couldNotReachBackend': 'Could not reach the backend to start listening.',
  'conversation.status.noSpeechDetected':
    'No speech detected — speech-to-text may be unavailable, or nothing was heard.',
  'conversation.listeningHeading': 'Listening…',
  'conversation.liveTranscript': 'live transcript',
  'conversation.sayToContinue': 'Say the wake word to continue the conversation',

  'media.title': 'Media',
  'media.placeholder': 'Media player — embedded video/audio surface',
  'media.voiceHints': 'Say "pause" · "close video" · "play on Spotify instead"',
  'media.launchedFrom':
    'Opened from the Now Playing tile — say "close" or use the button below to return.',
  'media.backToDashboard': 'Back to dashboard',

  'photoFrame.title': 'Photo Frame',
  'photoFrame.placeholder': 'Fullscreen slideshow',
  'photoFrame.voiceHints': 'Say "next photo" · "pause slideshow" · "exit photo frame"',
  'photoFrame.launchedFrom': 'Say "exit photo frame" or use the button below to return.',
  'photoFrame.disabledTitle': 'Photo Frame is turned off',
  'photoFrame.disabledDescription': 'Turn it back on from Settings to use this screen.',
  'photoFrame.backToSettings': 'Go to Settings',
  'photoFrame.backToDashboard': 'Back to dashboard',
}

export type TranslationKey = keyof typeof en

export const es = {
  'nav.primary': 'Principal',
  'nav.home': 'Inicio',
  'nav.conversation': 'Conversación',
  'nav.settings': 'Ajustes',
  'nav.fallbackToggle': 'Navegación manual (alternativa)',

  'appShell.skipToContent': 'Saltar al contenido',

  'health.title': 'Conexión con el backend',
  'health.checkingSrOnly': 'Comprobando el estado del backend…',
  'health.ok': 'El backend de {{appName}} está {{status}} ({{environment}})',
  'health.error': 'No se pudo conectar con el backend. ¿Está en ejecución?',

  'dashboard.weather.title': 'Clima',
  'dashboard.weather.description': 'El clima local de un vistazo.',
  'dashboard.reminders.title': 'Recordatorios',
  'dashboard.reminders.formTitleLabel': 'Título del recordatorio',
  'dashboard.reminders.titlePlaceholder': '¿De qué quieres que te recuerden?',
  'dashboard.reminders.remindAtLabel': 'Recordarme el',
  'dashboard.reminders.editTitleLabel': 'Editar título del recordatorio',
  'dashboard.reminders.editRemindAtLabel': 'Editar hora del recordatorio',
  'dashboard.reminders.add': 'Añadir',
  'dashboard.reminders.empty': 'No hay recordatorios próximos.',
  'dashboard.reminders.loadError': 'No se pudieron cargar los recordatorios.',
  'dashboard.reminders.markComplete': "Marcar '{{title}}' como completado",
  'dashboard.reminders.edit': "Editar '{{title}}'",
  'dashboard.reminders.delete': "Eliminar '{{title}}'",
  'dashboard.reminders.cancel': 'Cancelar',
  'dashboard.reminders.notified': 'Notificado',
  'dashboard.alarms.title': 'Alarmas',
  'dashboard.alarms.formLabelLabel': 'Etiqueta de la alarma',
  'dashboard.alarms.labelPlaceholder': '¿Para qué es esta alarma?',
  'dashboard.alarms.timeLabel': 'Hora de la alarma',
  'dashboard.alarms.editLabelLabel': 'Editar etiqueta de la alarma',
  'dashboard.alarms.editTimeLabel': 'Editar hora de la alarma',
  'dashboard.alarms.add': 'Añadir',
  'dashboard.alarms.empty': 'No hay alarmas configuradas.',
  'dashboard.alarms.loadError': 'No se pudieron cargar las alarmas.',
  'dashboard.alarms.selectAtLeastOneDay': 'Selecciona al menos un día.',
  'dashboard.alarms.toggleEnabled': "Cambiar '{{label}}'",
  'dashboard.alarms.edit': "Editar '{{label}}'",
  'dashboard.alarms.delete': "Eliminar '{{label}}'",
  'dashboard.alarms.cancel': 'Cancelar',
  'dashboard.alarms.day.monday.short': 'Lun',
  'dashboard.alarms.day.monday.full': 'Lunes',
  'dashboard.alarms.day.tuesday.short': 'Mar',
  'dashboard.alarms.day.tuesday.full': 'Martes',
  'dashboard.alarms.day.wednesday.short': 'Mié',
  'dashboard.alarms.day.wednesday.full': 'Miércoles',
  'dashboard.alarms.day.thursday.short': 'Jue',
  'dashboard.alarms.day.thursday.full': 'Jueves',
  'dashboard.alarms.day.friday.short': 'Vie',
  'dashboard.alarms.day.friday.full': 'Viernes',
  'dashboard.alarms.day.saturday.short': 'Sáb',
  'dashboard.alarms.day.saturday.full': 'Sábado',
  'dashboard.alarms.day.sunday.short': 'Dom',
  'dashboard.alarms.day.sunday.full': 'Domingo',
  'dashboard.todo.title': 'Tareas',
  'dashboard.todo.description': 'Tu lista de tareas.',
  'dashboard.shopping.title': 'Lista de compras',
  'dashboard.shopping.description': 'Una lista de compras compartida.',
  'dashboard.comingSoon': 'Próximamente',
  'dashboard.assistantReady': '{{appName}} está listo — di "{{wakeWord}}"',
  'dashboard.assistantPushToTalkOnly':
    'Solo pulsar para hablar — la palabra de activación está desactivada',
  'dashboard.nowPlaying.title': 'Reproduciendo',
  'dashboard.nowPlaying.placeholderTrack': 'Nada sonando todavía',
  'dashboard.nowPlaying.placeholderSub': 'Abre la vista de medios para conectar un reproductor.',
  'dashboard.nowPlaying.open': 'Abrir vista de medios',
  'dashboard.quickActions.title': 'Acciones rápidas',
  'dashboard.quickActions.hint1': '"Reproduce las noticias"',
  'dashboard.quickActions.hint2': '"Atenúa las luces" · "Pon un temporizador"',
  'dashboard.photoFrame.title': 'Marco de fotos',
  'dashboard.photoFrame.rotating': 'Recuerdos rotativos',
  'dashboard.photoFrame.voiceHint': 'Di "muéstrame más fotos"',
  'dashboard.photoFrame.expand': 'Ampliar marco de fotos',
  'dashboard.search.title': 'Buscar',
  'dashboard.search.placeholder': 'Buscar en la web…',
  'dashboard.search.submit': 'Buscar',
  'dashboard.search.loadingSrOnly': 'Buscando…',
  'dashboard.search.unavailable':
    'La búsqueda web aún no está configurada para este asistente — pide a un administrador que configure SEARCH_PROVIDER_URL.',
  'dashboard.search.error': 'Algo salió mal. Inténtalo de nuevo.',
  'dashboard.search.noResults': 'Sin resultados para "{{query}}".',

  'common.save': 'Guardar',
  'common.saved': 'Guardado.',
  'common.backToHome': 'Volver al inicio',
  'common.enabled': 'Activado',
  'common.disabled': 'Desactivado',
  'common.theme.system': 'Igual que el sistema',
  'common.theme.light': 'Claro',
  'common.theme.dark': 'Oscuro',

  'settings.title': 'Ajustes',
  'settings.subtitle': 'Ajustable por voz — "{{wakeWord}}, cambia mi voz a cálida"',
  'settings.loadingSrOnly': 'Cargando ajustes…',
  'settings.loadError': 'No se pudieron cargar los ajustes. ¿Está el backend en ejecución?',
  'settings.saveError': 'No se pudieron guardar los ajustes.',
  'settings.runSetupAgain': 'Repetir la configuración',
  'settings.assistantName.label': 'Nombre del asistente',
  'settings.assistantName.description':
    'Se muestra en toda la aplicación y se usa en la voz y el saludo.',
  'settings.theme.label': 'Tema',
  'settings.theme.description':
    'El valor predeterminado para un navegador que aún no ha elegido claro u oscuro.',
  'settings.voiceHeading': 'Voz',
  'settings.wakeWord.label': 'Palabra de activación',
  'settings.wakeWord.description': 'Qué palabra de activación preentrenada escucha el asistente.',
  'settings.wakeWord.heyJarvis': 'Hey Jarvis',
  'settings.wakeWord.heyMycroft': 'Hey Mycroft',
  'settings.wakeWord.alexa': 'Alexa',
  'settings.wakeWord.heyRhasspy': 'Hey Rhasspy',
  'settings.sensitivity.label': 'Sensibilidad de la palabra de activación',
  'settings.sensitivity.description':
    'Un valor más alto detecta más activaciones, pero arriesga más falsos positivos.',
  'settings.listeningMode.label': 'Modo de escucha',
  'settings.listeningMode.description':
    'Escucha permanente reacciona a la palabra de activación por sí sola; solo pulsar para hablar reacciona cuando presionas el botón.',
  'settings.listeningMode.always': 'Escucha permanente',
  'settings.listeningMode.pushToTalk': 'Solo pulsar para hablar',
  'settings.stt.label': 'Voz a texto',
  'settings.stt.description':
    'Convierte tu voz en texto tras una activación. Pulsar para hablar (arriba) siempre funciona igualmente.',
  'settings.sttModel.label': 'Modelo de voz a texto',
  'settings.sttModel.description':
    'Los modelos más grandes son más precisos pero necesitan más RAM y tiempo — consulta docs/architecture/07_DEPLOYMENT.md.',
  'settings.sttModel.tinyEn': 'Tiny (solo inglés) — el más rápido, recomendado para Raspberry Pi',
  'settings.sttModel.tiny': 'Tiny (multilingüe)',
  'settings.sttModel.baseEn': 'Base (solo inglés)',
  'settings.sttModel.base': 'Base (multilingüe)',
  'settings.sttModel.smallEn': 'Small (solo inglés) — necesita más RAM',
  'settings.sttModel.small': 'Small (multilingüe) — necesita más RAM',
  'settings.language.label': 'Idioma de voz a texto',
  'settings.language.description':
    "Una etiqueta de estilo BCP-47, p. ej. 'en' o 'es' — también fija el idioma del panel.",
  'settings.tts.label': 'Texto a voz',
  'settings.tts.description': 'Dice las respuestas en voz alta.',
  'settings.ttsVoice.label': 'Voz de texto a voz',
  'settings.ttsVoice.description':
    "Un nombre de voz de Piper, p. ej. 'en_US-lessac-low' — explora voces en huggingface.co/rhasspy/piper-voices.",
  'settings.ttsVoice.recommended': 'Recomendadas para este idioma: {{voices}}.',

  'settings.appearanceHeading': 'Apariencia',
  'settings.colorTheme.label': 'Tema de color',
  'settings.colorTheme.description': 'Colores de acento usados en las pantallas de voz.',
  'settings.colorTheme.auroraViolet': 'Aurora Violeta',
  'settings.colorTheme.sunsetAmber': 'Ámbar Atardecer',
  'settings.colorTheme.emeraldOcean': 'Océano Esmeralda',
  'settings.colorTheme.roseNebula': 'Nebulosa Rosa',
  'settings.colorTheme.cyberLime': 'Lima Cyber',
  'settings.colorTheme.midnightSapphire': 'Zafiro Medianoche',
  'settings.glowIntensity.label': 'Intensidad del brillo',
  'settings.glowIntensity.description': 'Qué tan fuerte se ve el brillo/resaltado de los bordes.',
  'settings.glowIntensity.subtle': 'Sutil',
  'settings.glowIntensity.balanced': 'Equilibrado',
  'settings.glowIntensity.neon': 'Neón',
  'settings.motionEnergy.label': 'Energía del movimiento',
  'settings.motionEnergy.description':
    'Qué tan rápido se mueven las animaciones — baja para una pantalla más tranquila.',
  'settings.motionEnergy.calm': 'Tranquilo',
  'settings.motionEnergy.dynamic': 'Dinámico',
  'settings.photoFrame.label': 'Panel de marco de fotos',
  'settings.photoFrame.description': 'Muestra el panel de fotos rotativo en el panel principal.',

  'onboarding.title': 'Configuración del asistente',
  'onboarding.loadingSrOnly': 'Cargando los ajustes actuales…',
  'onboarding.loadError':
    'No se pudieron cargar los ajustes actuales. ¿Está el backend en ejecución?',
  'onboarding.name.stepLabel': 'Paso 1 de 3 — Nombra a tu asistente',
  'onboarding.nameLabel': '¿Cómo debemos llamar a tu asistente?',
  'onboarding.nameDescription': 'Se usa en toda la aplicación y en la voz y el saludo.',
  'onboarding.themeDescription':
    'Puedes cambiar entre claro y oscuro en cualquier momento desde Ajustes.',
  'onboarding.saveError': 'No se pudieron guardar tus ajustes. Inténtalo de nuevo.',
  'onboarding.getStarted': 'Comenzar',
  'onboarding.skip': 'Omitir por ahora',
  'onboarding.continue': 'Continuar',
  'onboarding.back': 'Atrás',
  'onboarding.wakeWord.stepLabel': 'Paso 2 de 3 — Configuración de la palabra de activación',
  'onboarding.wakeWord.instruction': 'Di "{{wakeWord}}" tres veces para que aprenda tu voz',
  'onboarding.wakeWord.hint': 'No hace falta escribir — solo habla cuando se te indique.',
  'onboarding.wakeWord.simulate': 'Simular una detección (demo)',
  'onboarding.wakeWord.detected': '¡Te escuché! ({{count}}/3)',
  'onboarding.appearance.stepLabel': 'Paso 3 de 3 — Hazlo tuyo',
  'onboarding.appearance.heading': 'Hazlo tuyo',
  'onboarding.appearance.intro':
    'Elige un estilo para las pantallas de voz — puedes cambiarlo cuando quieras desde Ajustes.',

  'notFound.title': 'Página no encontrada',
  'notFound.description': 'La página que buscas no existe o se ha movido.',
  'error.title': 'Algo salió mal',
  'error.genericDescription': 'Ocurrió un error inesperado. Intenta recargar la página.',

  'conversation.title': 'Conversación',
  'conversation.pushToTalk': 'Pulsar para hablar',
  'conversation.listeningInProgress': 'Escuchando…',
  'conversation.startListening': 'Empezar a escuchar',
  'conversation.sttUnavailable':
    'La conversión de voz a texto no está disponible en este servidor{{reasonSuffix}} — las transcripciones no aparecerán, pero los eventos de activación sí se mostrarán abajo.',
  'conversation.ttsUnavailable':
    'Las respuestas habladas no están disponibles ahora mismo — las transcripciones seguirán apareciendo como texto.',
  'conversation.empty':
    'Aún no se ha dicho nada — pulsa "Pulsar para hablar" o di la palabra de activación para empezar.',
  'conversation.youSaid': 'Dijiste:',
  'conversation.assistantSaid': 'El asistente dijo:',
  'conversation.status.connecting': 'Conectando…',
  'conversation.status.connectingToPipeline': 'Conectando con el sistema de voz…',
  'conversation.status.ready': 'Listo.',
  'conversation.status.disconnectedReconnecting': 'Desconectado del sistema de voz. Reconectando…',
  'conversation.status.listening': 'Escuchando tu solicitud.',
  'conversation.status.heardThinking': 'Se oyó: {{text}}. Pensando.',
  'conversation.status.speaking': 'Hablando: {{text}}',
  'conversation.status.speakUnavailable':
    'Transcrito, pero una respuesta hablada no está disponible ahora mismo.',
  'conversation.status.couldNotReachBackend':
    'No se pudo conectar con el backend para empezar a escuchar.',
  'conversation.status.noSpeechDetected':
    'No se detectó voz — puede que la conversión de voz a texto no esté disponible, o no se oyó nada.',
  'conversation.listeningHeading': 'Escuchando…',
  'conversation.liveTranscript': 'transcripción en vivo',
  'conversation.sayToContinue': 'Di la palabra de activación para continuar la conversación',

  'media.title': 'Multimedia',
  'media.placeholder': 'Reproductor multimedia — superficie de vídeo/audio incrustada',
  'media.voiceHints': 'Di "pausa" · "cerrar vídeo" · "reproducir en Spotify en su lugar"',
  'media.launchedFrom':
    'Abierto desde el panel Reproduciendo — di "cerrar" o usa el botón de abajo para volver.',
  'media.backToDashboard': 'Volver al panel principal',

  'photoFrame.title': 'Marco de fotos',
  'photoFrame.placeholder': 'Presentación a pantalla completa',
  'photoFrame.voiceHints':
    'Di "siguiente foto" · "pausar presentación" · "salir del marco de fotos"',
  'photoFrame.launchedFrom': 'Di "salir del marco de fotos" o usa el botón de abajo para volver.',
  'photoFrame.disabledTitle': 'El marco de fotos está desactivado',
  'photoFrame.disabledDescription': 'Actívalo de nuevo desde Ajustes para usar esta pantalla.',
  'photoFrame.backToSettings': 'Ir a Ajustes',
  'photoFrame.backToDashboard': 'Volver al panel principal',
} satisfies Record<TranslationKey, string>

export type Locale = 'en' | 'es'

export const SUPPORTED_LOCALES: Locale[] = ['en', 'es']
export const DEFAULT_LOCALE: Locale = 'en'

export const dictionaries: Record<Locale, Record<TranslationKey, string>> = { en, es }

// A full BCP-47 tag for each supported locale, for Intl.DateTimeFormat/etc.
// (native Date#toLocaleString APIs want a real tag, not our short locale
// code) — see components/dashboard/ClockWidget.tsx.
export const INTL_TAG: Record<Locale, string> = { en: 'en-US', es: 'es-ES' }

// A small curated set of known-good Piper voices per language — Piper's
// full catalog (huggingface.co/rhasspy/piper-voices) is too large to
// enumerate, so `tts_voice` stays a free-text setting (see
// docs/features/013_Text_To_Speech.md), but a couple of concrete
// recommendations per language make "voice packs per language" discoverable
// instead of requiring a trip to the catalog for every deployment. Keyed by
// the primary language subtag (e.g. "es" from "es-ES").
export const RECOMMENDED_TTS_VOICES: Record<string, string[]> = {
  en: ['en_US-lessac-low', 'en_US-amy-medium', 'en_GB-alan-medium'],
  es: ['es_ES-davefx-medium', 'es_MX-ald-medium'],
  fr: ['fr_FR-siwis-medium'],
  de: ['de_DE-thorsten-medium'],
}

// The dashboard's display language tracks the same `default_language`
// setting that drives STT transcription (see docs/features/032_Multilingual.md)
// — one authoritative language setting, not a separate "UI language" one.
// Only the primary subtag matters here ("es" from "es-ES"); unsupported or
// not-yet-loaded values fall back to English rather than erroring, same
// fail-soft spirit as the rest of this app's Settings-driven UI.
export function resolveLocale(bcp47Tag: string | undefined): Locale {
  if (!bcp47Tag) return DEFAULT_LOCALE
  const primary = bcp47Tag.split('-')[0]?.toLowerCase()
  const match = SUPPORTED_LOCALES.find((locale) => locale === primary)
  return match ?? DEFAULT_LOCALE
}
