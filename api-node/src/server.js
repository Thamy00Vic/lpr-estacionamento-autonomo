const express = require('express');
const cors = require('cors');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

// Armazenamento em memória para o estado atual do pátio e histórico de eventos
const veiculosEstacionados = new Map();
const historicoMovimentacoes = [];

const REGEX_PLACA_BR_MERCOSUL = /^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$/;

// Health check da API
app.get('/', (req, res) => {
  res.json({
    sistema: 'API Estacionamento Autônomo LPR',
    status: 'online',
    vagas_ocupadas: veiculosEstacionados.size
  });
});

// Recebe a leitura do módulo de visão e alterna automaticamente entre ENTRADA e SAÍDA
app.post('/api/lpr/registrar', (req, res) => {
  const { placa } = req.body;

  if (!placa || typeof placa !== 'string') {
    return res.status(400).json({ erro: 'Placa ausente ou formato inválido.' });
  }

  const placaFormatada = placa.trim().toUpperCase();

  if (!REGEX_PLACA_BR_MERCOSUL.test(placaFormatada)) {
    return res.status(400).json({ erro: 'Placa fora do padrão Brasil/Mercosul (7 caracteres).' });
  }

  const agora = new Date();

  // Veículo ausente no pátio: registra entrada e libera cancela
  if (!veiculosEstacionados.has(placaFormatada)) {
    const registroEntrada = {
      placa: placaFormatada,
      entrada: agora.toISOString(),
      status: 'ESTACIONADO'
    };

    veiculosEstacionados.set(placaFormatada, registroEntrada);
    historicoMovimentacoes.push({ tipo: 'ENTRADA', ...registroEntrada });

    console.log(`[ENTRADA] ${placaFormatada} | ${agora.toLocaleTimeString()}`);

    return res.status(201).json({
      acao: 'ENTRADA_LIBERADA',
      mensagem: `Cancela aberta para entrada do veículo ${placaFormatada}`,
      dados: registroEntrada
    });
  }

  // Veículo já presente no pátio: calcula permanência, registra saída e libera cancela
  const dadosEntrada = veiculosEstacionados.get(placaFormatada);
  const horaEntrada = new Date(dadosEntrada.entrada);
  const minutosPermanencia = Math.max(1, Math.round((agora - horaEntrada) / 60000));

  veiculosEstacionados.delete(placaFormatada);

  const registroSaida = {
    placa: placaFormatada,
    entrada: dadosEntrada.entrada,
    saida: agora.toISOString(),
    permanencia_minutos: minutosPermanencia,
    status: 'FINALIZADO'
  };

  historicoMovimentacoes.push({ tipo: 'SAIDA', ...registroSaida });

  console.log(`[SAÍDA] ${placaFormatada} | ${agora.toLocaleTimeString()} (${minutosPermanencia} min)`);

  return res.status(200).json({
    acao: 'SAIDA_LIBERADA',
    mensagem: `Cancela aberta para saída do veículo ${placaFormatada}`,
    dados: registroSaida
  });
});

// Retorna veículos ativos no pátio e histórico completo de movimentações
app.get('/api/lpr/patio', (req, res) => {
  res.json({
    total_no_patio: veiculosEstacionados.size,
    veiculos_ativos: Array.from(veiculosEstacionados.values()),
    historico: historicoMovimentacoes
  });
});

app.listen(PORT, () => {
  console.log(`Servidor LPR ativo em http://localhost:${PORT}`);
});