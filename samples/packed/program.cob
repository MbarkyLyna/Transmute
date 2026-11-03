       IDENTIFICATION DIVISION.
       PROGRAM-ID. PACKED.
      * COMP-3 (packed decimal) fields and their stored bytes.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-IN         PIC S9(5)V99.
       01 WS-RATE       PIC 9(2)V99.
       01 WS-AMT        PIC S9(5)V99 COMP-3.
       01 WS-AMT-B REDEFINES WS-AMT.
          05 WS-AB      PIC X OCCURS 4 TIMES.
       01 WS-FEE        PIC S9(5)V99 COMP-3.
       01 WS-FEE-B REDEFINES WS-FEE.
          05 WS-FB      PIC X OCCURS 4 TIMES.
       01 WS-CODE       PIC 9(4) COMP-3.
       01 WS-CODE-B REDEFINES WS-CODE.
          05 WS-CB      PIC X OCCURS 3 TIMES.
       01 WS-I          PIC 9.
       01 WS-ORD        PIC 999.
       01 WS-OUT        PIC --,--9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-INPUT
           PERFORM COMPUTE-FEE
           PERFORM DUMP-BYTES
           STOP RUN.
       READ-INPUT.
           ACCEPT WS-IN
           ACCEPT WS-RATE
           MOVE WS-IN TO WS-AMT
           MOVE WS-IN TO WS-CODE.
       COMPUTE-FEE.
           COMPUTE WS-FEE ROUNDED = WS-AMT * WS-RATE / 100
           MOVE WS-AMT TO WS-OUT
           DISPLAY "AMOUNT " WS-OUT
           MOVE WS-FEE TO WS-OUT
           DISPLAY "FEE    " WS-OUT
           DISPLAY "AMT=[" WS-AMT "]"
           DISPLAY "FEE=[" WS-FEE "]"
           DISPLAY "CODE=[" WS-CODE "]".
       DUMP-BYTES.
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 4
               COMPUTE WS-ORD = FUNCTION ORD(WS-AB(WS-I)) - 1
               DISPLAY "AMT BYTE " WS-I " = " WS-ORD
           END-PERFORM
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 4
               COMPUTE WS-ORD = FUNCTION ORD(WS-FB(WS-I)) - 1
               DISPLAY "FEE BYTE " WS-I " = " WS-ORD
           END-PERFORM
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 3
               COMPUTE WS-ORD = FUNCTION ORD(WS-CB(WS-I)) - 1
               DISPLAY "CODE BYTE " WS-I " = " WS-ORD
           END-PERFORM.
