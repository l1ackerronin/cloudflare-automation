#!/usr/bin/env python3

import requests
import argparse
import sys
import inquirer  # For interactive menus

# ⚠️ Insert your API Token here
API_TOKEN = "YOUR_API_HERE"

HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

# Color codes for UI
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def truncate_text(text, max_length):
    """Truncates long text to prevent table distortion"""
    if text and len(text) > max_length:
        return text[:max_length-3] + "..."
    return text

def get_account_id():
    """Automatically fetch the user account ID"""
    url = "https://api.cloudflare.com/client/v4/accounts"
    try:
        response = requests.get(url, headers=HEADERS)
        data = response.json()
        if data['success'] and data['result']:
            return data['result'][0]['id']
        return None
    except:
        return None

def get_zone_details(domain_name):
    """Fetch Zone ID and Status by domain name"""
    url = "https://api.cloudflare.com/client/v4/zones"
    params = {"name": domain_name}
    try:
        response = requests.get(url, headers=HEADERS, params=params)
        data = response.json()
        if data['success'] and len(data['result']) > 0:
            return data['result'][0]
        else:
            return None
    except:
        return None

# ==========================================
# 1. DOMAIN MANAGEMENT (List, Create, Remove)
# ==========================================

def get_all_domains():
    """List all domains"""
    url = "https://api.cloudflare.com/client/v4/zones"
    params = {"per_page": 50}
    try:
        response = requests.get(url, headers=HEADERS, params=params)
        data = response.json()
        if data['success']:
            zones = data['result']
            print(f"\n{Colors.GREEN}[+] Total Domains: {data['result_info']['total_count']}{Colors.ENDC}\n")
            print(f"{Colors.BOLD}{'Domain Name':<30} | {'Status':<10} | {'Zone ID'}{Colors.ENDC}")
            print("-" * 80)
            for zone in zones:
                status_color = Colors.GREEN if zone['status'] == 'active' else Colors.WARNING
                print(f"{zone['name']:<30} | {status_color}{zone['status'].upper():<10}{Colors.ENDC} | {zone['id']}")
            print("-" * 80)
        else:
            print(f"{Colors.FAIL}[!] Error: {data['errors'][0]['message']}{Colors.ENDC}")
    except Exception as e:
        print(f"{Colors.FAIL}[!] Request Error: {e}{Colors.ENDC}")

def create_new_zone(domain_name):
    """Create new domain + Turn AI Bot Off + Show NS"""
    print(f"\n{Colors.BOLD}[+] Adding New Site to Cloudflare: {Colors.BLUE}{domain_name}{Colors.ENDC}")
    
    account_id = get_account_id()
    if not account_id:
        print(f"{Colors.FAIL}[!] Could not fetch Account ID.{Colors.ENDC}")
        return

    url = "https://api.cloudflare.com/client/v4/zones"
    payload = {"name": domain_name, "account": {"id": account_id}, "type": "full"}

    try:
        print("... Contacting Cloudflare ...")
        response = requests.post(url, headers=HEADERS, json=payload)
        data = response.json()

        if data['success']:
            result = data['result']
            zone_id = result['id']
            print(f"\n{Colors.GREEN}[+] Domain Added Successfully!{Colors.ENDC}")
            print(f"    Status: {Colors.WARNING}{result['status'].upper()}{Colors.ENDC}")

            # --- AI Bot Settings OFF ---
            print(f"    Configuring: {Colors.BOLD}AI Scrapers & Crawlers -> OFF{Colors.ENDC}")
            ai_url = f"https://api.cloudflare.com/client/v4/zones/{zone_id}/settings/ai_scrapers_and_crawlers"
            requests.patch(ai_url, headers=HEADERS, json={"value": "off"})
            # ---------------------------

            print(f"\n{Colors.BOLD}[!] ACTION REQUIRED: Update your Nameservers to:{Colors.ENDC}")
            print("-" * 50)
            if 'name_servers' in result:
                for ns in result['name_servers']:
                    print(f"    > {Colors.BLUE}{ns}{Colors.ENDC}")
            else:
                print("    NS records not generated yet. Check dashboard.")
            print("-" * 50)
        else:
            print(f"\n{Colors.FAIL}[!] Failed: {data['errors'][0]['message']}{Colors.ENDC}")
    except Exception as e:
        print(f"\n{Colors.FAIL}[!] Error: {e}{Colors.ENDC}")

def remove_entire_zone(domain_name):
    """Delete a domain"""
    print(f"\n{Colors.FAIL}{Colors.BOLD}[!] DANGER: Removing Domain (Zone): {Colors.BLUE}{domain_name}{Colors.ENDC}")
    
    zone_info = get_zone_details(domain_name)
    if not zone_info:
        print(f"{Colors.FAIL}[!] Domain '{domain_name}' not found.{Colors.ENDC}")
        return

    questions = [inquirer.Confirm('confirm', message=f"{Colors.FAIL}Are you sure you want to PERMANENTLY delete {domain_name}?{Colors.ENDC}", default=False)]
    if inquirer.prompt(questions)['confirm']:
        url = f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}"
        requests.delete(url, headers=HEADERS)
        print(f"\n{Colors.GREEN}[+] Domain deleted successfully.{Colors.ENDC}")
    else:
        print(f"\n{Colors.WARNING}Cancelled.{Colors.ENDC}")

# ==========================================
# 2. DNS MANAGEMENT (List, Add, Edit, Delete)
# ==========================================

def get_dns_records(domain_name):
    """Show DNS records"""
    print(f"\n[+] Searching for: {Colors.BLUE}{domain_name}{Colors.ENDC}...")
    zone_info = get_zone_details(domain_name)
    if not zone_info:
        print(f"{Colors.FAIL}[!] Domain not found.{Colors.ENDC}")
        return

    print(f"    Current Status: {Colors.GREEN if zone_info['status']=='active' else Colors.WARNING}{zone_info['status'].upper()}{Colors.ENDC}")
    if zone_info['status'] == 'pending' and 'name_servers' in zone_info:
         print(f"    {Colors.WARNING}[!] Nameservers:{Colors.ENDC} {', '.join(zone_info['name_servers'])}")
    print("-" * 95)

    url = f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records"
    try:
        res = requests.get(url, headers=HEADERS, params={"per_page": 100}).json()
        if res['success']:
            records = res['result']
            print(f"{Colors.GREEN}[+] Found {len(records)} records:{Colors.ENDC}\n")
            print(f"{Colors.BOLD}{'Type':<6} | {'Name':<30} | {'Content':<40} | {'Proxied'}{Colors.ENDC}")
            print("-" * 95)
            for r in records:
                proxied = f"{Colors.WARNING}Yes{Colors.ENDC}" if r['proxied'] else "No"
                print(f"{r['type']:<6} | {truncate_text(r['name'],30):<30} | {truncate_text(r['content'],40):<40} | {proxied}")
            print("-" * 95)
    except Exception as e: print(f"{Colors.FAIL}[!] Error: {e}{Colors.ENDC}")

def add_dns_record(domain_name):
    """Add new DNS record"""
    print(f"\n{Colors.BOLD}[+] Adding New DNS Record for: {Colors.BLUE}{domain_name}{Colors.ENDC}")
    zone_info = get_zone_details(domain_name)
    if not zone_info: return

    q = [
        inquirer.List('type', message="Type", choices=['A', 'CNAME', 'TXT', 'MX', 'AAAA', 'NS'], carousel=True),
        inquirer.Text('name', message="Name (@ for root)"),
        inquirer.Text('content', message="Content (IP/Target)"),
        inquirer.List('proxied', message="Proxy (CDN)?", choices=['Yes', 'No'], carousel=True),
    ]
    ans = inquirer.prompt(q)
    if not ans: return

    payload = {
        "type": ans['type'], "name": ans['name'], "content": ans['content'], 
        "ttl": 1, "proxied": True if ans['proxied'] == 'Yes' else False
    }
    
    res = requests.post(f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records", headers=HEADERS, json=payload).json()
    if res['success']: print(f"\n{Colors.GREEN}[+] Record Added.{Colors.ENDC}")
    else: print(f"\n{Colors.FAIL}[!] Failed: {res['errors'][0]['message']}{Colors.ENDC}")

def delete_dns_record(domain_name):
    """Delete DNS record"""
    zone_info = get_zone_details(domain_name)
    if not zone_info: return
    
    res = requests.get(f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records", headers=HEADERS, params={"per_page": 100}).json()
    records = res['result']
    if not records: print("No records found."); return

    choices = [(f"{r['type']} | {truncate_text(r['name'], 25)}", r['id']) for r in records]
    ans = inquirer.prompt([inquirer.List('rid', message="Delete which?", choices=choices)])
    
    if ans and inquirer.prompt([inquirer.Confirm('c', message="Confirm Delete?", default=False)])['c']:
        requests.delete(f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records/{ans['rid']}", headers=HEADERS)
        print(f"\n{Colors.GREEN}[+] Deleted.{Colors.ENDC}")

def edit_dns_record(domain_name):
    """Edit DNS record"""
    zone_info = get_zone_details(domain_name)
    if not zone_info: return

    res = requests.get(f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records", headers=HEADERS, params={"per_page": 100}).json()
    records = res['result']
    if not records: return

    record_map = {r['id']: r for r in records}
    choices = [(f"{r['type']} | {truncate_text(r['name'], 25)}", r['id']) for r in records]
    
    ans = inquirer.prompt([inquirer.List('rid', message="Edit which?", choices=choices)])
    if not ans: return
    
    curr = record_map[ans['rid']]
    new_vals = inquirer.prompt([
        inquirer.List('type', message="Type", choices=['A', 'CNAME', 'TXT', 'MX'], default=curr['type']),
        inquirer.Text('name', message="Name", default=curr['name']),
        inquirer.Text('content', message="Content", default=curr['content']),
        inquirer.List('proxied', message="Proxy", choices=['Yes', 'No'], default='Yes' if curr['proxied'] else 'No')
    ])
    
    if new_vals:
        payload = {
            "type": new_vals['type'], "name": new_vals['name'], "content": new_vals['content'], 
            "ttl": 1, "proxied": True if new_vals['proxied'] == 'Yes' else False
        }
        requests.put(f"https://api.cloudflare.com/client/v4/zones/{zone_info['id']}/dns_records/{ans['rid']}", headers=HEADERS, json=payload)
        print(f"\n{Colors.GREEN}[+] Updated.{Colors.ENDC}")

# ==========================================
# 3. EMAIL ROUTING INFO (Only Info)
# ==========================================

def get_email_info(domain_name):
    """Show Email Routing Info for a specific domain"""
    print(f"\n{Colors.BOLD}[+] Email Routing Info for: {Colors.BLUE}{domain_name}{Colors.ENDC}")
    
    zone_info = get_zone_details(domain_name)
    if not zone_info:
        print(f"{Colors.FAIL}[!] Domain not found.{Colors.ENDC}")
        return
    zone_id = zone_info['id']
    
    try:
        # Rules (Custom Emails)
        rules_url = f"https://api.cloudflare.com/client/v4/zones/{zone_id}/email/routing/rules"
        rules_res = requests.get(rules_url, headers=HEADERS, params={"per_page": 50}).json()
        
        # Addresses (Destinations) - Account Level
        account_id = zone_info['account']['id']
        dest_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/email/routing/addresses"
        dest_res = requests.get(dest_url, headers=HEADERS).json()

        # 1. Show Custom Rules
        print(f"\n{Colors.BOLD}Custom Addresses (Rules):{Colors.ENDC}")
        print("-" * 70)
        print(f"{'Custom Email':<35} | {'Forward To'}")
        print("-" * 70)
        
        if rules_res['success'] and rules_res['result']:
            for rule in rules_res['result']:
                if rule['enabled']:
                    # Extract Matcher and Action
                    custom_addr = "Unknown"
                    forward_to = "Unknown"
                    
                    for m in rule['matchers']:
                        if m['type'] == 'literal' and m['field'] == 'to':
                            custom_addr = m['value']
                    
                    for a in rule['actions']:
                        if a['type'] == 'forward':
                            forward_to = ", ".join(a['value'])
                    
                    print(f"{custom_addr:<35} | {forward_to}")
        else:
             print(f"{Colors.WARNING}   No active rules found.{Colors.ENDC}")

        # 2. Show Destination Addresses
        print(f"\n{Colors.BOLD}Verified Destinations:{Colors.ENDC}")
        print("-" * 50)
        print(f"{'Email Address':<35} | {'Status'}")
        print("-" * 50)
        
        if dest_res['success'] and dest_res['result']:
            for email in dest_res['result']:
                status = f"{Colors.GREEN}Verified{Colors.ENDC}" if email['verified'] else f"{Colors.FAIL}Pending{Colors.ENDC}"
                print(f"{email['email']:<35} | {status}")
        else:
             print(f"{Colors.WARNING}   No destination addresses found.{Colors.ENDC}")
        
        print("-" * 70 + "\n")

    except Exception as e:
        print(f"{Colors.FAIL}[!] Error fetching email info: {e}{Colors.ENDC}")


# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    parser = argparse.ArgumentParser(description="Cloudflare Automation Ultimate Tool")
    
    # Global Flags
    parser.add_argument("--list", action="store_true", help="List all domains")
    parser.add_argument("--create", type=str, help="Add NEW domain")
    parser.add_argument("--remove", type=str, help="Delete domain")
    
    # Domain Specific Flags
    parser.add_argument("--domain", type=str, help="Target Domain")
    parser.add_argument("--email", type=str, help="Check Email Routing Info") 
    parser.add_argument("--info", action="store_true", help="Show Email Details") # Required for email info
    
    # DNS Flags
    parser.add_argument("--dns", action="store_true", help="Show DNS")
    parser.add_argument("--add", action="store_true", help="Add DNS Record")
    parser.add_argument("--edit", action="store_true", help="Edit DNS Record")
    parser.add_argument("--delete", action="store_true", help="Delete DNS Record")

    args = parser.parse_args()

    # Logic Routing
    if args.create: create_new_zone(args.create)
    elif args.remove: remove_entire_zone(args.remove)
    elif args.list: get_all_domains()
    elif args.email:
        # Show info only if --info is present
        if args.info:
            get_email_info(args.email)
        else:
            print(f"{Colors.WARNING}[!] To see email info, use: --email {args.email} --info{Colors.ENDC}")
    elif args.domain:
        if args.add: add_dns_record(args.domain)
        elif args.edit: edit_dns_record(args.domain)
        elif args.delete: delete_dns_record(args.domain)
        else: get_dns_records(args.domain)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
