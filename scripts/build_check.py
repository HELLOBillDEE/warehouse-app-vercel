#!/usr/bin/env python3
"""Generate check.html (standalone ตรวจยา page, no login) from index.html.

Re-run after changing the ตรวจยา page in index.html:
    python3 scripts/build_check.py
"""
import re, sys, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
src = (root / 'index.html').read_text(encoding='utf-8')
lines = src.split('\n')

def find(pattern, start=0):
    for i in range(start, len(lines)):
        if re.search(pattern, lines[i]):
            return i
    sys.exit('marker not found: ' + pattern)

style_start = find(r'^\s*<style>') + 1
style_end = find(r'^\s*</style>')
fonts = [l for l in lines[:style_start] if 'fonts.googleapis' in l or 'fonts.gstatic' in l]

cg_start = find(r'^\s*const CHEMICAL_GROUPS = \[')
cg_end = find(r'^\s*const chemGroupInfo = ', cg_start)
moa_start = find(r'^\s*// ฐานข้อมูลรหัสกลไกการออกฤทธิ์')
moa_end = find(r'^\s*const PRODUCT_IO_COLUMNS')  # ChemicalCheck is the last thing before this

supabase_url = re.search(r"supabaseUrl = '([^']+)'", src).group(1)
supabase_key = re.search(r"supabaseKey = '([^']+)'", src).group(1)

shared_code = '\n'.join(lines[cg_start:cg_end + 1]) + '\n\n' + '\n'.join(lines[moa_start:moa_end])

html = f'''<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ตรวจยา</title>
    <meta name="robots" content="noindex,nofollow">
    <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
    <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
    <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
{chr(10).join(fonts)}
    <style>
{chr(10).join(lines[style_start:style_end])}
        .container {{ flex-direction: column !important; }}
        .main-content {{ padding: 22px 28px; }}
        @media (max-width: 760px) {{ .main-content {{ padding: 18px 14px; }} }}
    </style>
</head>
<body>
    <div id="root"></div>
    <script type="text/babel">
        // ไฟล์นี้สร้างอัตโนมัติจาก index.html ด้วย scripts/build_check.py — อย่าแก้ตรงนี้
        const {{ useState, useEffect }} = React;
        const {{ createClient }} = supabase;
        const client = createClient('{supabase_url}', '{supabase_key}');

{shared_code}

        // โหลดเฉพาะคอลัมน์ที่ใช้ในหน้าตรวจยา (ไม่ดึงราคา/ต้นทุน)
        const PRODUCT_COLS = 'id,product_code,name,company,category,unit,chemical_group,active_ingredient,mechanism_of_action,usage_info,applicable_crops,restrictions';

        function CheckApp() {{
            const [state, setState] = useState({{ loading: true, error: null, products: [], stock: [], locations: [] }});
            useEffect(() => {{
                (async () => {{
                    try {{
                        let products = [];
                        for (let i = 0; i < 10; i++) {{
                            const r = await client.from('products').select(PRODUCT_COLS).range(i * 1000, i * 1000 + 999);
                            if (r.error) throw r.error;
                            products = products.concat(r.data || []);
                            if (!r.data || r.data.length < 1000) break;
                        }}
                        const [st, lo] = await Promise.all([
                            client.from('product_location_stock').select('product_id,location_id,quantity').limit(10000),
                            client.from('storage_locations').select('id,name')
                        ]);
                        if (st.error) throw st.error;
                        if (lo.error) throw lo.error;
                        setState({{ loading: false, error: null, products, stock: st.data || [], locations: lo.data || [] }});
                    }} catch (err) {{
                        setState(s => ({{ ...s, loading: false, error: err.message || String(err) }}));
                    }}
                }})();
            }}, []);
            if (state.loading) return <div className="container"><div className="loading">กำลังโหลดข้อมูล...</div></div>;
            if (state.error) return <div className="container"><div className="main-content"><div className="alert alert-error">โหลดข้อมูลไม่สำเร็จ: {{state.error}}</div></div></div>;
            return (
                <div className="container">
                    <div className="main-content">
                        <ChemicalCheck products={{state.products}} stock={{state.stock}} locations={{state.locations}} />
                    </div>
                </div>
            );
        }}

        ReactDOM.render(<CheckApp />, document.getElementById('root'));
    </script>
</body>
</html>
'''
(root / 'check.html').write_text(html, encoding='utf-8')
print('wrote', root / 'check.html', len(html), 'bytes')
