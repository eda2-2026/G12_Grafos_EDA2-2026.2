#define _POSIX_C_SOURCE 200809L

#include "bfs/bfs.h"
#include "dfs/dfs.h"
#include "grafo/grafo.h"
#include "reverso/reverso.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define LINHA_BUFFER_TAM 512
#define BUSCAR_LIMITE_PADRAO 20
#define BUSCAR_LIMITE_MAX 100

static long tempo_agora_us(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000000L + ts.tv_nsec / 1000L;
}

static void imprimir_json_string(const char *s) {
    putchar('"');
    if (s) {
        for (const unsigned char *p = (const unsigned char *)s; *p; p++) {
            switch (*p) {
                case '"':  fputs("\\\"", stdout); break;
                case '\\': fputs("\\\\", stdout); break;
                case '\b': fputs("\\b", stdout);  break;
                case '\f': fputs("\\f", stdout);  break;
                case '\n': fputs("\\n", stdout);  break;
                case '\r': fputs("\\r", stdout);  break;
                case '\t': fputs("\\t", stdout);  break;
                default:
                    if (*p < 0x20) {
                        printf("\\u%04x", *p);
                    } else {
                        putchar(*p);
                    }
                    break;
            }
        }
    }
    putchar('"');
}

static void imprimir_erro(const char *mensagem) {
    fputs("{\"status\":\"ERRO\",\"mensagem\":", stdout);
    imprimir_json_string(mensagem);
    fputs("}\n", stdout);
    fflush(stdout);
}

static int contem_substring_ci(const char *texto, const char *termo) {
    if (!texto || !termo || !*termo) {
        return 0;
    }
    size_t len_termo = strlen(termo);
    for (const char *p = texto; *p; p++) {
        size_t i = 0;
        while (i < len_termo && p[i] &&
               tolower((unsigned char)p[i]) == tolower((unsigned char)termo[i])) {
            i++;
        }
        if (i == len_termo) {
            return 1;
        }
    }
    return 0;
}

static int comeca_com_ci(const char *texto, const char *prefixo) {
    if (!texto || !prefixo || !*prefixo) {
        return 0;
    }
    while (*prefixo) {
        if (!*texto ||
            tolower((unsigned char)*texto) != tolower((unsigned char)*prefixo)) {
            return 0;
        }
        texto++;
        prefixo++;
    }
    return 1;
}

static void comando_info(const Grafo *g) {
    printf("{\"status\":\"OK\",\"vertices\":%d,\"arestas\":%d}\n",
           g->num_vertices, g->num_arestas);
    fflush(stdout);
}

static void comando_analisar(const Grafo *g, const char *pacote) {
    int id = grafo_buscar_id_por_nome(g, pacote);
    if (id < 0) {
        imprimir_erro("Pacote nao encontrado");
        return;
    }

    long t0 = tempo_agora_us();
    ResultadoDFS *res = dfs_analisar_pacote(g, id);
    long dt = tempo_agora_us() - t0;

    if (!res) {
        imprimir_erro("Falha ao executar DFS");
        return;
    }

    if (res->tem_ciclo) {
        fputs("{\"status\":\"CICLO\",\"pacote\":", stdout);
        imprimir_json_string(g->vertices[id].nome);
        printf(",\"tamanho\":%d,\"tempo_us\":%ld,\"ciclo\":[",
               res->tamanho_ciclo, dt);
        for (int i = 0; i < res->tamanho_ciclo; i++) {
            if (i > 0) putchar(',');
            imprimir_json_string(g->vertices[res->ciclo[i]].nome);
        }
        fputs("]}\n", stdout);
    } else {
        fputs("{\"status\":\"OK\",\"pacote\":", stdout);
        imprimir_json_string(g->vertices[id].nome);
        printf(",\"quantidade\":%d,\"tempo_us\":%ld,\"ordem\":[",
               res->tamanho_ordem, dt);
        for (int i = 0; i < res->tamanho_ordem; i++) {
            if (i > 0) putchar(',');
            imprimir_json_string(g->vertices[res->ordem_instalacao[i]].nome);
        }
        fputs("]}\n", stdout);
    }

    fflush(stdout);
    dfs_liberar_resultado(res);
}

static void comando_impacto(const Grafo *g, const Grafo *rev, const char *pacote) {
    int id = grafo_buscar_id_por_nome(g, pacote);
    if (id < 0) {
        imprimir_erro("Pacote nao encontrado");
        return;
    }

    long t0 = tempo_agora_us();
    ResultadoImpacto *res = reverso_analisar_impacto(rev, id);
    long dt = tempo_agora_us() - t0;

    if (!res) {
        imprimir_erro("Falha ao executar analise de impacto");
        return;
    }

    fputs("{\"status\":\"OK\",\"pacote\":", stdout);
    imprimir_json_string(g->vertices[id].nome);
    printf(",\"quantidade\":%d,\"tempo_us\":%ld,\"afetados\":[",
           res->quantidade, dt);
    for (int i = 0; i < res->quantidade; i++) {
        if (i > 0) putchar(',');
        imprimir_json_string(g->vertices[res->ids_afetados[i]].nome);
    }
    fputs("]}\n", stdout);
    fflush(stdout);

    reverso_liberar_impacto(res);
}

static void comando_rota(const Grafo *g, const char *origem, const char *destino) {
    int id_origem = grafo_buscar_id_por_nome(g, origem);
    if (id_origem < 0) {
        imprimir_erro("Pacote de origem nao encontrado");
        return;
    }

    int id_destino = grafo_buscar_id_por_nome(g, destino);
    if (id_destino < 0) {
        imprimir_erro("Pacote de destino nao encontrado");
        return;
    }

    long t0 = tempo_agora_us();
    ResultadoRota *res = bfs_menor_caminho(g, id_origem, id_destino);
    long dt = tempo_agora_us() - t0;

    if (!res) {
        imprimir_erro("Falha ao executar BFS");
        return;
    }

    fputs("{\"status\":\"OK\",\"origem\":", stdout);
    imprimir_json_string(g->vertices[id_origem].nome);
    fputs(",\"destino\":", stdout);
    imprimir_json_string(g->vertices[id_destino].nome);
    printf(",\"encontrada\":%s,\"tamanho\":%d,\"tempo_us\":%ld,\"caminho\":[",
           res->encontrada ? "true" : "false", res->tamanho, dt);
    for (int i = 0; i < res->tamanho; i++) {
        if (i > 0) putchar(',');
        imprimir_json_string(g->vertices[res->caminho[i]].nome);
    }
    fputs("]}\n", stdout);
    fflush(stdout);

    bfs_liberar_rota(res);
}

static void comando_subgrafo(const Grafo *g, const char *pacote, int max_nos) {
    int id_alvo = grafo_buscar_id_por_nome(g, pacote);
    if (id_alvo < 0) {
        imprimir_erro("Pacote nao encontrado");
        return;
    }

    int n = g->num_vertices;
    unsigned char *no_subgrafo = (unsigned char *)calloc((size_t)n, sizeof(unsigned char));
    int *fila = (int *)malloc((size_t)n * sizeof(int));
    if (!no_subgrafo || !fila) {
        free(no_subgrafo);
        free(fila);
        imprimir_erro("Falha de alocacao de memoria");
        return;
    }

    long t0 = tempo_agora_us();
    int inicio = 0;
    int fim = 0;
    int truncado = 0;

    no_subgrafo[id_alvo] = 1;
    fila[fim++] = id_alvo;

    while (inicio < fim) {
        int u = fila[inicio++];
        NoAresta *a = g->vertices[u].lista_adj;
        while (a) {
            int v = a->id_destino;
            if (v >= 0 && v < n && !no_subgrafo[v]) {
                if (max_nos > 0 && fim >= max_nos) {
                    truncado = 1;
                } else {
                    no_subgrafo[v] = 1;
                    fila[fim++] = v;
                }
            }
            a = a->prox;
        }
    }
    long dt = tempo_agora_us() - t0;

    fputs("{\"status\":\"OK\",\"pacote\":", stdout);
    imprimir_json_string(g->vertices[id_alvo].nome);
    printf(",\"truncado\":%s,\"tempo_us\":%ld,\"nos\":[",
           truncado ? "true" : "false", dt);

    for (int i = 0; i < fim; i++) {
        const Vertice *v = &g->vertices[fila[i]];
        if (i > 0) putchar(',');
        printf("{\"id\":%d,\"nome\":", v->id);
        imprimir_json_string(v->nome);
        fputs(",\"versao\":", stdout);
        imprimir_json_string(v->versao);
        printf(",\"tamanho_kb\":%ld}", v->tamanho_kb);
    }

    fputs("],\"arestas\":[", stdout);
    int primeira_aresta = 1;
    for (int i = 0; i < fim; i++) {
        int u = fila[i];
        NoAresta *a = g->vertices[u].lista_adj;
        while (a) {
            int v = a->id_destino;
            if (v >= 0 && v < n && no_subgrafo[v]) {
                if (!primeira_aresta) putchar(',');
                putchar('[');
                imprimir_json_string(g->vertices[u].nome);
                putchar(',');
                imprimir_json_string(g->vertices[v].nome);
                putchar(']');
                primeira_aresta = 0;
            }
            a = a->prox;
        }
    }
    fputs("]}\n", stdout);
    fflush(stdout);

    free(no_subgrafo);
    free(fila);
}

static void comando_buscar(const Grafo *g, const char *termo, int limite) {
    if (limite <= 0) {
        limite = BUSCAR_LIMITE_PADRAO;
    } else if (limite > BUSCAR_LIMITE_MAX) {
        limite = BUSCAR_LIMITE_MAX;
    }

    int *encontrados = (int *)malloc((size_t)limite * sizeof(int));
    if (!encontrados) {
        imprimir_erro("Falha de alocacao de memoria");
        return;
    }

    int qtd = 0;
    /* Primeira passagem: prioriza pacotes que comecam com o termo */
    for (int i = 0; i < g->num_vertices && qtd < limite; i++) {
        if (g->vertices[i].id != -1 && comeca_com_ci(g->vertices[i].nome, termo)) {
            encontrados[qtd++] = i;
        }
    }

    /* Segunda passagem: completa com pacotes que contem o termo no meio */
    for (int i = 0; i < g->num_vertices && qtd < limite; i++) {
        if (g->vertices[i].id != -1 &&
            !comeca_com_ci(g->vertices[i].nome, termo) &&
            contem_substring_ci(g->vertices[i].nome, termo)) {
            encontrados[qtd++] = i;
        }
    }

    fputs("{\"status\":\"OK\",\"termo\":", stdout);
    imprimir_json_string(termo);
    printf(",\"quantidade\":%d,\"resultados\":[", qtd);
    for (int i = 0; i < qtd; i++) {
        if (i > 0) putchar(',');
        imprimir_json_string(g->vertices[encontrados[i]].nome);
    }
    fputs("]}\n", stdout);
    fflush(stdout);

    free(encontrados);
}

int main(int argc, char **argv) {
    const char *caminho_pacotes = (argc >= 2) ? argv[1] : "dados/pacotes.csv";
    const char *caminho_deps = (argc >= 3) ? argv[2] : "dados/dependencias.csv";

    long t0 = tempo_agora_us();
    Grafo *g = carregar_grafo_csv(caminho_pacotes, caminho_deps);
    if (!g) {
        imprimir_erro("Falha ao carregar CSVs de pacotes e dependencias");
        return 1;
    }

    Grafo *rev = grafo_criar_reverso(g);
    if (!rev) {
        grafo_liberar(g);
        imprimir_erro("Falha ao construir grafo reverso");
        return 1;
    }
    long tempo_carga_us = tempo_agora_us() - t0;

    printf("{\"status\":\"READY\",\"vertices\":%d,\"arestas\":%d,\"tempo_carga_us\":%ld}\n",
           g->num_vertices, g->num_arestas, tempo_carga_us);
    fflush(stdout);

    char linha[LINHA_BUFFER_TAM];
    while (fgets(linha, sizeof(linha), stdin)) {
        char cmd[32] = {0};
        char arg1[128] = {0};
        char arg2[128] = {0};

        int lidos = sscanf(linha, "%31s %127s %127s", cmd, arg1, arg2);
        if (lidos <= 0) {
            continue;
        }

        if (strcmp(cmd, "SAIR") == 0) {
            fputs("{\"status\":\"BYE\"}\n", stdout);
            fflush(stdout);
            break;
        } else if (strcmp(cmd, "INFO") == 0) {
            comando_info(g);
        } else if (strcmp(cmd, "ANALISAR") == 0) {
            if (lidos < 2) {
                imprimir_erro("Uso: ANALISAR <pacote>");
            } else {
                comando_analisar(g, arg1);
            }
        } else if (strcmp(cmd, "IMPACTO") == 0) {
            if (lidos < 2) {
                imprimir_erro("Uso: IMPACTO <pacote>");
            } else {
                comando_impacto(g, rev, arg1);
            }
        } else if (strcmp(cmd, "ROTA") == 0) {
            if (lidos < 3) {
                imprimir_erro("Uso: ROTA <origem> <destino>");
            } else {
                comando_rota(g, arg1, arg2);
            }
        } else if (strcmp(cmd, "SUBGRAFO") == 0) {
            if (lidos < 2) {
                imprimir_erro("Uso: SUBGRAFO <pacote> [max_nos]");
            } else {
                int max_nos = (lidos >= 3) ? atoi(arg2) : 0;
                comando_subgrafo(g, arg1, max_nos);
            }
        } else if (strcmp(cmd, "BUSCAR") == 0) {
            if (lidos < 2) {
                imprimir_erro("Uso: BUSCAR <termo> [limite]");
            } else {
                int limite = (lidos >= 3) ? atoi(arg2) : BUSCAR_LIMITE_PADRAO;
                comando_buscar(g, arg1, limite);
            }
        } else {
            imprimir_erro("Comando desconhecido");
        }
    }

    grafo_liberar(rev);
    grafo_liberar(g);
    return 0;
}
