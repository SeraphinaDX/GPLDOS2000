# SPDX-License-Identifier: GPL-3.0-only
"""Record FOR grammar, iteration and batch interactions on disposable media."""
import argparse
from pathlib import Path
from commandmatrix import run

BODIES={
    'literal':'FOR %%i IN (one two three) DO ECHO [%%i]',
    'empty':'FOR %%i IN () DO ECHO forbidden',
    'delimiters':'FOR %%i IN (one,two;three=four) DO ECHO [%%i]',
    'quotes':'FOR %%i IN ("one two" three) DO ECHO [%%i]',
    'case':'FOR %%i IN (one two) DO ECHO [%%i][%%I]',
    'repeat':'FOR %%i IN (one two) DO ECHO %%i-%%i',
    'unused':'FOR %%i IN (one two) DO ECHO constant',
    'punctuation':'FOR %%! IN (one two) DO ECHO [%%!]',
    'wildcard':'FOR %%i IN (F*.FTX) DO ECHO [%%i]',
    'no-match':'FOR %%i IN (F*.ZZZ one) DO ECHO [%%i]',
    'mixed':'FOR %%i IN (first F*.FTX last) DO ECHO [%%i]',
    'directories':'FOR %%i IN (IFD*) DO ECHO [%%i]',
    'environment':'SET FORTEXT=one two\r\nFOR %%i IN (%FORTEXT%) DO ECHO [%%i]',
    'set':'FOR %%i IN (one two) DO SET FORLAST=%%i\r\nECHO [%FORLAST%]',
    'if':'FOR %%i IN (one two) DO IF %%i==two ECHO [%%i]',
    'call':'FOR %%i IN (one two) DO CALL FCHILD %%i\r\nECHO after',
    'nested':'FOR %%i IN (one two) DO FOR %%j IN (a b) DO ECHO [%%i][%%j]\r\nECHO after',
    'status':'FOR %%i IN (one two) DO ERR7.COM',
    'help':'FOR /?',
    'missing':'FOR',
    'missing-in':'FOR %%i (one) DO ECHO forbidden',
    'missing-do':'FOR %%i IN (one) ECHO forbidden',
    'missing-body':'FOR %%i IN (one) DO',
    'bad-variable':'FOR %%ij IN (one) DO ECHO forbidden',
}

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--native',action='store_true');p.add_argument('--stem',required=True)
    p.add_argument('--more',action='store_true')
    p.add_argument('--control',action='store_true')
    p.add_argument('--contexts',action='store_true')
    a=p.parse_args()
    files={'FCHILD.BAT':b'@ECHO OFF\r\nECHO child[%1]\r\n',
           'FCHAIN.BAT':b'@ECHO OFF\r\nECHO chain[%1]\r\n',
           'FSHIFT.BAT':b'@ECHO OFF\r\nFOR %%i IN (a b) DO SHIFT\r\nECHO shifted[%0][%1][%2]\r\n',
           'FNEST.BAT':b'@ECHO OFF\r\nFOR %%j IN (c d) DO ECHO [%%j]\r\nECHO child-after\r\n',
           'FD0.BAT':b'@ECHO OFF\r\nFOR %%j IN (c d) DO CALL FD1 %1 %%j\r\nECHO level0[%1]\r\n',
           'FD1.BAT':b'@ECHO OFF\r\nFOR %%k IN (e f) DO ECHO [%1][%2][%%k]\r\n',
           'FA.FTX':b'a','FB.FTX':b'b','FC.FBN':b'c'}
    bodies=BODIES if not a.more else {
        'lower':'for %%x in (a b) do echo [%%x]',
        'compact':'FOR %%i IN(a b) DO ECHO [%%i]',
        'adjacent':'FOR %%i IN (a b)DO ECHO [%%i]',
        'digit':'FOR %%1 IN (a b) DO ECHO [%%1]',
        'percent':'FOR %%%% IN (a b) DO ECHO [%%%%]',
        'empty-body-set':'FOR %%i IN () DO',
        'redirect':'FOR %%i IN (a b) DO ECHO [%%i]>FRESULT.TXT\r\nTYPE FRESULT.TXT',
        'append':'ECHO start>FRESULT.TXT\r\nFOR %%i IN (a b) DO ECHO [%%i]>>FRESULT.TXT\r\nTYPE FRESULT.TXT',
        'wild-path':'FOR %%i IN (A:\\F*.FTX) DO ECHO [%%i]',
        'wild-dot':'FOR %%i IN (.\\F*.FTX) DO ECHO [%%i]',
        'status-change':'ERR0.COM\r\nFOR %%i IN (a b) DO ERR7.COM',
        'after-nested':'FOR %%i IN (a b) DO FOR %%j IN (c d) DO ECHO forbidden\r\nFOR %%i IN (e f) DO ECHO [%%i]',
    }
    if a.control:
        bodies={
            'goto':'FOR %%i IN (a b) DO GOTO done\r\nECHO forbidden\r\n:done\r\nECHO done',
            'conditional-goto':'FOR %%i IN (a b c) DO IF %%i==b GOTO done\r\nECHO forbidden\r\n:done\r\nECHO done',
            'call-goto':'FOR %%i IN (a b) DO CALL GOTO done\r\nECHO forbidden\r\n:done\r\nECHO done',
            'shift':'CALL FSHIFT one two three four\r\nECHO after',
            'chain':'FOR %%i IN (a b) DO FCHAIN %%i\r\nECHO forbidden',
            'conditional-chain':'FOR %%i IN (a b c) DO IF %%i==b FCHAIN %%i\r\nECHO forbidden',
            'call-chain':'FOR %%i IN (a b) DO CALL FCHAIN %%i\r\nECHO after',
            'exit':'FOR %%i IN (a b) DO EXIT\r\nECHO forbidden',
            'call-nested':'FOR %%i IN (a b) DO CALL FNEST\r\nECHO after',
            'literal-search':'FOR %%i IN (F*.FTX) DO DIR /B FC.FBN\r\nECHO after',
            'cwd':'FOR %%i IN (IFDIR ..) DO CD %%i\r\nCD',
            'status-zero':'FOR %%i IN (a b) DO ERR0.COM',
        }
    if a.contexts:
        bodies={
            'deep-call':'FOR %%i IN (a b) DO CALL FD0 %%i\r\nECHO after',
            'wild-call-nested':'FOR %%i IN (F*.FTX) DO CALL FNEST\r\nECHO after',
            'child-goto':'FOR %%i IN (a b) DO CALL FGOTO %%i\r\nECHO after',
        }
        files['FGOTO.BAT']=b'@ECHO OFF\r\nFOR %%j IN (c d) DO GOTO done\r\nECHO forbidden\r\n:done\r\nECHO child[%1]\r\n'
    cases=[dict(name='for-'+name,body='@ECHO OFF\r\nERR7.COM\r\n'+body)
           for name,body in bodies.items()]
    run(cases,a.stem,clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
        files=files,capture_stderr=True,
        target_path=None if a.native else a.package/'COMMAND.COM',
        image_path=None if a.native else a.package/'gpldos-boot.img')

if __name__=='__main__':main()
