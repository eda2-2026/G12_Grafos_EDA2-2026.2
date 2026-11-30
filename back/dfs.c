#include "dfs.h"
#include <stdlib.h>
#include <string.h>

typedef struct ContextoDFS {
    CorDFS *cor;
    int *pai;
    int *pos_ordem;
    int topo_ordem;
    int tem_ciclo;
    int ciclo_inicio;
    int ciclo_fim;
} ContextoDFS;

static void dfs_visitar(const Grafo *g, int u, ContextoDFS *ctx) {
    ctx->cor[u] = DFS_CINZA;

    NoAresta *aresta = g->vertices[u].lista_adj;
    while (aresta) {
        int v = aresta->id_destino;
        if (v >= 0 && v < g->num_vertices) {
            if (ctx->cor[v] == DFS_CINZA) {
                ctx->tem_ciclo = 1;
                ctx->ciclo_inicio = v;
                ctx->ciclo_fim = u;
                return;
            }
            if (ctx->cor[v] == DFS_BRANCO) {
                ctx->pai[v] = u;
                dfs_visitar(g, v, ctx);
                if (ctx->tem_ciclo) {
                    return;
                }
            }
        }
        aresta = aresta->prox;
    }

    ctx->cor[u] = DFS_PRETO;
    ctx->pos_ordem[ctx->topo_ordem++] = u;
}

static int reconstruir_ciclo(const ContextoDFS *ctx, int num_vertices, int **ciclo_out, int *tam_out) {
    int inicio = ctx->ciclo_inicio;
    int fim = ctx->ciclo_fim;

    int passos = 1;
    int atual = fim;
    while (atual != inicio && atual != -1 && passos <= num_vertices) {
        atual = ctx->pai[atual];
        passos++;
    }

    if (atual != inicio) {
        return 0;
    }

    int tamanho = passos + 1;
    int *ciclo = (int *)malloc((size_t)tamanho * sizeof(int));
    if (!ciclo) {
        return 0;
    }

    ciclo[tamanho - 1] = inicio;
    atual = fim;
    for (int i = tamanho - 2; i >= 0; i--) {
        ciclo[i] = atual;
        atual = ctx->pai[atual];
    }

    *ciclo_out = ciclo;
    *tam_out = tamanho;
    return 1;
}

ResultadoDFS* dfs_analisar_pacote(const Grafo *g, int id_alvo) {
    if (!g || id_alvo < 0 || id_alvo >= g->num_vertices) {
        return NULL;
    }

    int n = g->num_vertices;
    ContextoDFS ctx;
    ctx.cor = (CorDFS *)calloc((size_t)n, sizeof(CorDFS));
    ctx.pai = (int *)malloc((size_t)n * sizeof(int));
    ctx.pos_ordem = (int *)malloc((size_t)n * sizeof(int));
    ctx.topo_ordem = 0;
    ctx.tem_ciclo = 0;
    ctx.ciclo_inicio = -1;
    ctx.ciclo_fim = -1;

    if (!ctx.cor || !ctx.pai || !ctx.pos_ordem) {
        free(ctx.cor);
        free(ctx.pai);
        free(ctx.pos_ordem);
        return NULL;
    }

    for (int i = 0; i < n; i++) {
        ctx.pai[i] = -1;
    }

    dfs_visitar(g, id_alvo, &ctx);

    ResultadoDFS *res = (ResultadoDFS *)calloc(1, sizeof(ResultadoDFS));
    if (!res) {
        free(ctx.cor);
        free(ctx.pai);
        free(ctx.pos_ordem);
        return NULL;
    }

    if (ctx.tem_ciclo) {
        res->tem_ciclo = 1;
        if (!reconstruir_ciclo(&ctx, n, &res->ciclo, &res->tamanho_ciclo)) {
            free(res);
            free(ctx.cor);
            free(ctx.pai);
            free(ctx.pos_ordem);
            return NULL;
        }
    } else if (ctx.topo_ordem > 0) {
        res->ordem_instalacao = (int *)malloc((size_t)ctx.topo_ordem * sizeof(int));
        if (!res->ordem_instalacao) {
            free(res);
            free(ctx.cor);
            free(ctx.pai);
            free(ctx.pos_ordem);
            return NULL;
        }
        memcpy(res->ordem_instalacao, ctx.pos_ordem, (size_t)ctx.topo_ordem * sizeof(int));
        res->tamanho_ordem = ctx.topo_ordem;
    }

    free(ctx.cor);
    free(ctx.pai);
    free(ctx.pos_ordem);
    return res;
}

void dfs_liberar_resultado(ResultadoDFS *res) {
    if (!res) {
        return;
    }
    free(res->ordem_instalacao);
    free(res->ciclo);
    free(res);
}
