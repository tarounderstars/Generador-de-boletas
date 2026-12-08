<p align="center"><img src="generador/recursos/logo_220.png" width="160" alt="Logo de koy"></p>

<h1 align="center">Generador de boletas</h1>
<p align="center"><b>koy · software de libertad</b> · versión 1.0.0<br>
<i>El software debería ser para todos, no solo para quienes pueden pagarlo</i></p>

Programa gratuito para Windows que genera boletas de rifa con números, las acomoda sobre tu propio diseño y las deja listas para imprimir y cortar.

<p align="center"><img src="capturas/generar.png" width="800" alt="Pantalla Generar boletas"></p>

## Descargar

Ve a [Releases](../../releases), descarga `GeneradorBoletas.zip`, descomprímelo y abre `GeneradorBoletas.exe`. No necesita instalación.

La primera vez Windows puede decir "Windows protegió su PC": haz clic en **Más información → Ejecutar de todas formas**. El aviso sale porque el programa no tiene firma digital de pago.

## Cómo funciona

Todo se hace en tres pasos:

1. **Datos**: eliges cuántos números lleva cada boleta, cómo se reparten y qué textos se imprimen.
2. **Plantilla**: acomodas los números, los textos y el QR sobre la imagen de tu boleta.
3. **Guardar**: eliges una carpeta y el programa crea ahí una carpeta con la fecha del día con el PDF listo para imprimir, la generación guardada (`.gnb`) y la lista de números sobrantes.

## Opciones

### Generar boletas
- 3, 4 o 5 dígitos (del 000 al 99999).
- De 1 a 25 números por boleta, repartidos en 1, 2 o 4 grupos.
- De 1 a 30 boletas por hoja; las columnas se acomodan solas para que las boletas salgan lo más grandes posible.
- Números en secuencia o al azar, con secuencia solo en el primer número o en todos.
- Tres formas de reparto: Normal, Varios y Tepito.
- Textos impresos en cada boleta: fecha, teléfono, nombre de la rifa, caducidad y un código de 17 dígitos.

### Editor de plantilla
- Acepta imágenes jpg, jpeg, png y pdf.
- Arrastra los cuadros de números, los textos y el código QR; la esquina de cada cuadro cambia su tamaño.
- Fuente, tamaño, color y negrita para los números y los textos.
- Papel Carta, Oficio, Legal o A4, en horizontal o vertical, con margen y separación para cortar.
- Vista previa de impresión antes de generar.

<p align="center"><img src="capturas/editor.png" width="800" alt="Editor de plantilla"></p>

### Estilos
- **Guardar como estilo** guarda todo: la imagen, los textos, las posiciones, las letras, el QR, las medidas de la hoja y los datos de generación.
- Elige un estilo y tus boletas salen siempre iguales.
- **Exportar e importar estilos** en un archivo .zip para pasarlos a otra computadora o a una instalación nueva.

### Código QR
- Escribe un enlace (página, WhatsApp, Facebook…) y el programa hace el QR al momento.
- Se imprime en cada boleta, con el tamaño y el lugar que elijas en el editor.
- El QR lleva el enlace adentro, así que no caduca: funciona mientras el enlace exista.
- También puedes guardarlo como imagen PNG.

<p align="center"><img src="capturas/qr.png" width="800" alt="Generador de código QR"></p>

### Herramientas
- **Volver a imprimir**: abre una generación guardada y vuelve a imprimirla con la misma imagen u otra.
- **Buscar número**: dice en qué boleta, hoja y grupo quedó un número.
- **Verificar código**: comprueba que el código de una boleta corresponde a su fecha.
- **Revisar repetidos**: confirma que ningún número aparezca en más de una boleta.

### Personalizar
- Tema claro u oscuro.
- Tamaño de la interfaz, para pantallas chicas como las de laptop.
- Contraseña opcional que el programa pide cada vez que se abre.

<p align="center"><img src="capturas/personalizar.png" width="800" alt="Personalizar"></p>

## Usar el código

Requiere Python 3 en Windows y Microsoft Edge (para crear el PDF).

```
cd generador
pip install -r requirements.txt
python app.py
```

Pon tus imágenes de boleta en `generador/fondos/`. Para armar el .exe se usa PyInstaller.

## Licencia

[GPL-3.0](LICENSE): puedes usarlo, copiarlo, modificarlo y compartirlo. Si compartes una versión modificada, debe seguir siendo libre y con su código abierto.
