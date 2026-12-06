"""Costanti per l'integrazione Modbus Sniffer."""

from homeassistant.const import CONF_NAME

DOMAIN = "modbus_sniffer"
CONFIG_ENTRY_VERSION = 8
CONFIG_ENTRY_MINOR_VERSION = 2
DATA_HUB = "hub"
DATA_LISTENERS = "listeners"

CONF_SENSORS = "sensors"
CONF_REGISTER = "register"
CONF_SCALE = "scale"
CONF_OFFSET = "offset"
CONF_PRECISION = "precision"
CONF_STATE_MAP = "state_map"
CONF_SOURCE_HOST = "source_host"
CONF_UDP_PORT = "udp_port"
CONF_UNIT = "unit_of_measurement"
CONF_DEVICE_CLASS = "device_class"
CONF_STATE_CLASS = "state_class"
CONF_ICON = "icon"
CONF_FORCE_UPDATE = "force_update"
CONF_DEVICE = "device"
CONF_UNIT_ID = "unit_id"
CONF_INCLUDE_DEFAULTS = "include_defaults"
CONF_CONFIRM_WRITES = "confirm_writes"
CONF_POWER_SENSOR = "power_sensor"
CONF_CONNECTION_MODE = "connection_mode"
CONF_TCP_HOST = "tcp_host"
CONF_TCP_PORT = "tcp_port"
CONF_DEVICE_TYPE = "device_type"

MODE_UDP = "udp"
MODE_TCP = "tcp"

DEVICE_TYPE_IMMERGAS_AUDAX_12 = "immergas_audax_12"

DEVICE_TYPE_LABELS = {
    DEVICE_TYPE_IMMERGAS_AUDAX_12: "IMMERGAS Audax 12",
}

DEFAULT_SOURCE_HOST = "0.0.0.0"
DEFAULT_UDP_PORT = 7777
DEFAULT_TCP_PORT = 502
DEFAULT_SCALE = 1.0
DEFAULT_OFFSET = 0.0
DEFAULT_PRECISION = None
DEFAULT_CONNECTION_MODE = MODE_UDP
DEFAULT_DEVICE_TYPE = DEVICE_TYPE_IMMERGAS_AUDAX_12

SIGNAL_REGISTER_UPDATE = f"{DOMAIN}_register_update"

ATTR_REGISTER = "register"
ATTR_RAW_VALUE = "raw_value"
ATTR_UNIT_ID = "unit_id"
ATTR_LAST_UPDATE = "last_update"

AUDAX_STATUS_REGISTER = 0x003F
AUDAX_DEFROST_PHASE = 7
AUDAX_PHASES = {
    1: "Raffreddamento",
    2: "Riscaldamento",
    AUDAX_DEFROST_PHASE: "Sbrinamento",
    21: "OFF",
    22: "Solo circolatore",
}

# Riscontri sul pannello Audax del 4 dicembre 2026, aggiunti nella config entry v6.
AUDAX_PANEL_SENSORS = [
    {
        CONF_NAME: name,
        CONF_REGISTER: register,
        CONF_SCALE: 0.1,
        CONF_PRECISION: 1,
        CONF_UNIT: "°C",
        CONF_DEVICE_CLASS: device_class,
        CONF_STATE_CLASS: "measurement",
    }
    for register, name, device_class in (
        (9, "Temperatura aspirazione compressore", "temperature"),
        (10, "Temperatura uscita compressore", "temperature"),
        (14, "Temperatura inverter", "temperature"),
        (15, "Surriscaldamento", "temperature_delta"),
        (16, "Surriscaldamento target", "temperature_delta"),
        (51, "Punto di controllo acqua", "temperature"),
        (52, "Temperatura acqua di controllo", "temperature"),
    )
] + [
    {
        CONF_NAME: name,
        CONF_REGISTER: register,
        CONF_SCALE: 0.1,
        CONF_PRECISION: 1,
        CONF_UNIT: "Hz",
        CONF_DEVICE_CLASS: "frequency",
        CONF_STATE_CLASS: "measurement",
    }
    for register, name in (
        (21, "Frequenza massima compressore"),
        (22, "Frequenza richiesta compressore"),
    )
] + [
    {CONF_REGISTER: 27, CONF_NAME: "Velocità ventola superiore", CONF_PRECISION: 0},
    {CONF_REGISTER: 28, CONF_NAME: "Velocità ventola inferiore", CONF_PRECISION: 0},
    {CONF_REGISTER: 101, CONF_NAME: "Ingresso ON/OFF", CONF_STATE_MAP: {0: "Off", 1: "On"}},
    {CONF_REGISTER: 105, CONF_NAME: "Flussostato", CONF_STATE_MAP: {0: "Off", 1: "On"}},
    {
        CONF_REGISTER: 372,
        CONF_NAME: "Ore di funzionamento PdC",
        CONF_PRECISION: 0,
        CONF_UNIT: "h",
        CONF_DEVICE_CLASS: "duration",
    },
    {CONF_REGISTER: 654, CONF_NAME: "Versione software scheda", CONF_PRECISION: 0},
]

# Nomi dei registri grezzi. Le attribuzioni per analogia sono indicate anche nella UI.
AUDAX_RAW_REGISTER_NAMES = {
    8: "Temperatura di saturazione in aspirazione",
    41: "Profilo di occupazione (probabile)",
    45: "Modalità effettiva del sistema",
    64: "Codice di stato del sistema (probabile)",
    91: "Stato integrazione",
    102: "Ingresso caldo/freddo",
    106: "Stato ingresso digitale DI5 (probabile)",
    202: "Stato sanitario",
    203: "Richiesta sanitario",
    206: "Temperatura accumulo sanitario",
    321: "Abilitazione test rapido (probabile)",
    344: "Codice anomalia inverter",
    350: "Codice primo allarme attivo",
    381: "Richiesta azzeramento contatore PdC",
    407: "Setpoint acqua in raffrescamento della scheda (probabile)",
    506: "Configurazione uscita digitale DO8 (probabile)",
    507: "Configurazione uscita digitale DO9 (probabile)",
    514: "Temperatura minima di integrazione",
    521: "Tipo di interfaccia utente (probabile)",
    527: "Codice accesso assistenza (probabile)",
    573: "Logica pompa aggiuntiva (probabile)",
    581: "Selezione curva riscaldamento della scheda (probabile)",
    582: "Temperatura esterna minima curva caldo della scheda (probabile)",
    583: "Temperatura esterna massima curva caldo della scheda (probabile)",
    586: "Selezione curva raffrescamento della scheda (probabile)",
    587: "Temperatura esterna minima curva freddo della scheda (probabile)",
    588: "Temperatura esterna massima curva freddo della scheda (probabile)",
    601: "Tipo di integrazione elettrica",
    602: "Tempo di attesa integrazione riscaldamento",
    604: "Temperatura di integrazione contemporanea",
    703: "Priorità acqua calda sanitaria (probabile)",
    719: "Tipo sonda accumulo sanitario (probabile)",
    720: "Correzione sonda accumulo sanitario (probabile)",
    761: "Abilitazione controllo JBus (probabile)",
    762: "Indirizzo unità JBus",
    763: "Codice velocità seriale JBus (probabile)",
    764: "Codice formato seriale JBus (probabile)",
}

AUDAX_BUS_SENSORS = [
    {
        CONF_REGISTER: 44,
        CONF_NAME: "Modalità richiesta dal pannello",
        CONF_STATE_MAP: {0: "Arresto", 1: "Raffreddamento", 2: "Riscaldamento"},
    },
    *(
        {CONF_REGISTER: register, CONF_NAME: f"{name} (grezzo)", CONF_PRECISION: 0}
        for register, name in AUDAX_RAW_REGISTER_NAMES.items()
    ),
    *(
        {CONF_REGISTER: register, CONF_NAME: f"Registro {register} (grezzo)", CONF_PRECISION: 0}
        for register in (801, 802, 807, 808, 809, 811)
    ),
]

DEFAULT_SENSOR_TEMPLATES_BY_DEVICE = {
    DEVICE_TYPE_IMMERGAS_AUDAX_12: [
        {
            CONF_NAME: "Temperatura esterna",
            CONF_REGISTER: 0x0001,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Temperatura ritorno",
            CONF_REGISTER: 0x0003,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Temperatura mandata",
            CONF_REGISTER: 0x0004,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Temperatura impianto calcolata",
            CONF_REGISTER: 0x0030,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Stato",
            CONF_REGISTER: AUDAX_STATUS_REGISTER,
            CONF_STATE_MAP: AUDAX_PHASES,
        },
        {
            CONF_NAME: "Temperatura refrigerante sullo scambiatore",
            CONF_REGISTER: 0x0005,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Setpoint di riscaldamento richiesto",
            CONF_REGISTER: 0x0191,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
        },
        {
            CONF_NAME: "Frequenza compressore",
            CONF_REGISTER: 0x0017,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "Hz",
            CONF_DEVICE_CLASS: "frequency",
            CONF_STATE_CLASS: "measurement",
        },
        {
            CONF_NAME: "Velocità circolatore",
            CONF_REGISTER: 0x0055,
            CONF_PRECISION: 0,
            CONF_UNIT: "%",
            CONF_STATE_CLASS: "measurement",
        },
        {
            CONF_NAME: "Temperatura batteria parte alta",
            CONF_REGISTER: 0x000C,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
            CONF_STATE_CLASS: "measurement",
        },
        {
            CONF_NAME: "Temperatura batteria parte bassa",
            CONF_REGISTER: 0x000B,
            CONF_SCALE: 0.1,
            CONF_PRECISION: 1,
            CONF_UNIT: "°C",
            CONF_DEVICE_CLASS: "temperature",
            CONF_STATE_CLASS: "measurement",
        },
        *AUDAX_PANEL_SENSORS,
        *AUDAX_BUS_SENSORS,
    ],
}
