/* ChronoOS - Motor de decisión por reglas (ADE).
 * No es IA ni aprende: cuenta eventos del Ledger y aplica umbrales fijos.
 * Ninguna acción aísla equipos todavía.
 *   once | guardian list | guardian approve N | guardian deny N | (sin args: ciclo continuo)
 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define LEDGER_PATH "./security/ledger/chrono_ledger.jsonl"
#define QUEUE "./var/db/guardian_queue.db"
#define MAXQ 2000

typedef enum { AUTO = 1, HUMANO = 2, DOBLE = 3 } Nivel;
typedef enum { ALERTA_IOT, ESCANEO_USB, AVISO_VEHICULO, AVISO_PLC, AVISO_ACCESO } Accion;
typedef struct { const char *evento; int warn, crit; Accion accion; Nivel nivel; const char *texto; } Regla;

static const Regla reglas[] = {
    {"IOT_ALARM", 3, 8, ALERTA_IOT, AUTO, "Enviar alerta por alarmas IoT"},
    {"USB_UNAUTHORIZED", 1, 3, ESCANEO_USB, AUTO, "Escanear hardware"},
    {"CAN_ANOMALY", 1, 3, AVISO_VEHICULO, HUMANO, "Registrar: revisar vehiculo (no lo aisla)"},
    {"MODBUS_BLOCKED", 2, 5, AVISO_PLC, HUMANO, "Registrar: revisar PLC (no lo aisla)"},
    {"CONTEXT_AUTH_FAIL", 3, 6, AVISO_ACCESO, DOBLE, "Registrar: revisar accesos (no bloquea)"},
};
#define NREGLAS ((int)(sizeof reglas / sizeof reglas[0]))

typedef struct { int id, regla; long cuando; char estado[16]; } Item;
static Item cola[MAXQ];
static int ncola;

/* Ejecuta sin shell. Devuelve 1 solo si terminó bien. */
static int correr(char *const argv[]) {
    fflush(NULL);
    pid_t p = fork();
    if (p < 0) return 0;
    if (p == 0) { execvp(argv[0], argv); _exit(127); }
    int st;
    return waitpid(p, &st, 0) == p && WIFEXITED(st) && WEXITSTATUS(st) == 0;
}

static int ledger(const char *tipo, const char *detalle) {
    char *a[] = {"./bin/chrono-ledger", "append", (char *)tipo, (char *)detalle, NULL};
    int ok = correr(a);
    if (!ok) fprintf(stderr, "AVISO: no se pudo escribir en el ledger (%s)\n", tipo);
    return ok;
}

static int ejecutar(const Regla *r) {
    char *alerta[] = {"chrono", "conjunto", "send", "ALERTA", "Multiples alarmas IoT", "ADE", NULL};
    char *usb[] = {"chrono", "hardware", "scan", NULL};
    if (r->accion == ALERTA_IOT) return correr(alerta);
    if (r->accion == ESCANEO_USB) return correr(usb);
    return ledger("ADE_REVISION_REQUERIDA", r->texto);
}

static void cargar(void) {
    FILE *f = fopen(QUEUE, "r");
    ncola = 0;
    if (!f) return;
    Item i;
    while (fscanf(f, "%d %d %ld %15s", &i.id, &i.regla, &i.cuando, i.estado) == 4) {
        if (i.regla < 0 || i.regla >= NREGLAS) continue;
        if (ncola == MAXQ) { memmove(cola, cola + 1, sizeof(Item) * (MAXQ - 1)); ncola--; }
        cola[ncola++] = i;
    }
    fclose(f);
}

static void guardar(void) {
    FILE *f = fopen(QUEUE ".tmp", "w");
    if (!f) { perror("cola"); exit(1); }
    for (int i = 0; i < ncola; i++)
        fprintf(f, "%d %d %ld %s\n", cola[i].id, cola[i].regla, cola[i].cuando, cola[i].estado);
    if (fclose(f) || rename(QUEUE ".tmp", QUEUE)) { perror("cola"); exit(1); }
}

static int pendiente(const Item *i) {
    return !strcmp(i->estado, "PENDIENTE") || !strcmp(i->estado, "CONFIRMAR");
}

/* Una acción por regla por hora, y nunca dos pendientes iguales. */
static int reciente(int regla) {
    for (int i = 0; i < ncola; i++)
        if (cola[i].regla == regla && (pendiente(&cola[i]) || time(NULL) - cola[i].cuando < 3600))
            return 1;
    return 0;
}

static int contar(const char *evento) {
    FILE *f = fopen(LEDGER_PATH, "r");
    if (!f) { fprintf(stderr, "AVISO: no se pudo leer %s\n", LEDGER_PATH); return 0; }
    char linea[4096], clave[128];
    snprintf(clave, sizeof clave, "\"event\":\"%s\"", evento);
    int n = 0;
    while (fgets(linea, sizeof linea, f)) {
        struct tm t = {0};
        t.tm_isdst = -1;
        if (strstr(linea, clave) &&
            strptime(linea, "{\"timestamp\":\"%Y-%m-%dT%H:%M:%S", &t) &&
            mktime(&t) >= time(NULL) - 3600) n++;
    }
    fclose(f);
    return n;
}

static void ciclo(void) {
    cargar();
    for (int r = 0; r < NREGLAS; r++) {
        int n = contar(reglas[r].evento);
        if (n >= reglas[r].warn && n < reglas[r].crit)
            printf("ADVERTENCIA: %s x%d\n", reglas[r].evento, n);
        if (n < reglas[r].crit || reciente(r)) continue;
        if (ncola == MAXQ) { memmove(cola, cola + 1, sizeof(Item) * (MAXQ - 1)); ncola--; }
        Item *i = &cola[ncola];
        *i = (Item){ncola ? cola[ncola - 1].id + 1 : 1, r, time(NULL), "PENDIENTE"};
        ncola++;
        if (reglas[r].nivel == AUTO) {
            strcpy(i->estado, ejecutar(&reglas[r]) ? "EJECUTADA" : "FALLIDA");
            printf("AUTO #%d %s: %s\n", i->id, reglas[r].texto, i->estado);
            ledger(strcmp(i->estado, "FALLIDA") ? "ADE_EJECUTADA" : "ADE_FALLIDA", reglas[r].texto);
        } else {
            printf("PENDIENTE #%d %s (%s x%d)\n", i->id, reglas[r].texto, reglas[r].evento, n);
            ledger("ADE_PENDIENTE", reglas[r].texto);
        }
    }
    guardar();
}

static int decidir(int id, int aprobar) {
    cargar();
    for (int k = 0; k < ncola; k++) {
        Item *i = &cola[k];
        if (i->id != id || !pendiente(i)) continue;
        const Regla *r = &reglas[i->regla];
        if (!aprobar) strcpy(i->estado, "NEGADA");
        else if (r->nivel == DOBLE && !strcmp(i->estado, "PENDIENTE")) strcpy(i->estado, "CONFIRMAR");
        else strcpy(i->estado, ejecutar(r) ? "EJECUTADA" : "FALLIDA");
        guardar();
        char tipo[32], detalle[160];
        snprintf(tipo, sizeof tipo, "ADE_%s", i->estado);
        snprintf(detalle, sizeof detalle, "#%d %s", id, r->texto);
        ledger(tipo, detalle);
        printf("#%d %s%s\n", id, i->estado,
               !strcmp(i->estado, "CONFIRMAR") ? ": repite approve para ejecutar" : "");
        return !strcmp(i->estado, "FALLIDA");
    }
    fprintf(stderr, "No hay accion pendiente #%d\n", id);
    return 1;
}

/* Un solo proceso a la vez toca la cola. */
static int bloquear(void) {
    int fd = open(QUEUE ".lock", O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (fd < 0 || flock(fd, LOCK_EX)) { perror("lock"); exit(1); }
    return fd;
}

int main(int argc, char **argv) {
    mkdir("./var", 0700);
    mkdir("./var/db", 0700);
    if (argc >= 3 && !strcmp(argv[1], "guardian")) {
        bloquear();
        if (!strcmp(argv[2], "list")) {
            cargar();
            for (int i = 0; i < ncola; i++)
                if (pendiente(&cola[i]))
                    printf("#%d %s %s\n", cola[i].id, cola[i].estado, reglas[cola[i].regla].texto);
            return 0;
        }
        int id = argc >= 4 ? atoi(argv[3]) : 0;
        if (!strcmp(argv[2], "approve")) return decidir(id, 1);
        if (!strcmp(argv[2], "deny")) return decidir(id, 0);
    }
    int una = argc == 2 && !strcmp(argv[1], "once");
    if (argc > 1 && !una) {
        fprintf(stderr, "uso: %s [once | guardian list|approve N|deny N]\n", argv[0]);
        return 2;
    }
    do {
        int fd = bloquear();
        ciclo();
        close(fd);
        fflush(stdout);
        if (!una) sleep(5);
    } while (!una);
    return 0;
}
