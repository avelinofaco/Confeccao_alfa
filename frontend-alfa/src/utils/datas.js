/**
 * Data de hoje para campo `<input type="date">`.
 *
 * `new Date().toISOString().slice(0, 10)` — o jeito curto, usado em outras telas — devolve
 * a data em **UTC**. No Brasil (UTC−3), das 21h à meia-noite isso é o dia seguinte: o
 * campo ofereceria uma data futura, que o servidor recusa. Montado a partir dos
 * componentes locais, o valor é sempre o dia de quem está digitando.
 */
const doisDigitos = (valor) => String(valor).padStart(2, '0');

/** "2026-11-29" no fuso de quem usa o sistema. */
export const dataDeHoje = (agora = new Date()) =>
  `${agora.getFullYear()}-${doisDigitos(agora.getMonth() + 1)}-${doisDigitos(agora.getDate())}`;
