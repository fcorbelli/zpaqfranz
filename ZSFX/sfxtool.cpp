/*
sfxtool
From the SFX modules (zsfx.exe, zsfx32.exe) to the source of zpaqfranz, and back.
See SFX.md

Written by Franco Corbelli
https://github.com/fcorbelli
MIT License. libzpaq (by Matt Mahoney) is public domain

sfxtool sha256 FILE...
	The SHA-256 of some files

sfxtool check SHA256SUMS.txt
	Check the files listed there (hash, two spaces, name). From the current folder

sfxtool mime INPUT OUTPUT
	INPUT in base64 (MIME64), a single line without an end of line

sfxtool inject SOURCE NEWSOURCE VERSION zsfx.exe zsfx.zpaq zsfx32.exe zsfx32.zpaq
	Write NEWSOURCE: it is SOURCE (a zpaqfranz.cpp) with the two modules, their SHA-256 and their VERSION
	(ex. 66.1). SOURCE is never written. Every .zpaq must decompress exactly to its .exe

sfxtool extract SOURCE zsfx.exe zsfx32.exe
	Write the two modules that are inside SOURCE

sfxtool verify SOURCE zsfx.exe zsfx32.exe
	THE ONE TO TRUST THE BLOBS. The modules inside SOURCE, decoded and decompressed, must be equal, byte by
	byte, to the .exe files (that you have just built), and to the SHA-256 written in SOURCE

Exit code: 0 everything is OK, 1 something is different, 2 error
*/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <vector>
#include <stdexcept>
#include "libzpaq.h"

using std::string;
using std::vector;

void libzpaq::error(const char* msg)
{
	throw std::runtime_error(msg);
}
static void fail(const string& i_message)
{
	throw std::runtime_error(i_message);
}

///////////////////////////////// files

static string load(const string& i_name)
{
	FILE* f=fopen(i_name.c_str(),"rb");
	if (f==NULL)
		fail("cannot open "+i_name);
	string			data;
	vector<char>	buffer(1<<20);
	size_t			n;
	while ((n=fread(&buffer[0],1,buffer.size(),f))>0)
		data.append(&buffer[0],n);
	const bool bad=ferror(f)!=0;
	fclose(f);
	if (bad)
		fail("cannot read "+i_name);
	return data;
}

/// never over something that is there
static void save(const string& i_name,const string& i_data)
{
	FILE* f=fopen(i_name.c_str(),"rb");
	if (f!=NULL)
	{
		fclose(f);
		fail(i_name+" is already there: delete it first");
	}
	f=fopen(i_name.c_str(),"wb");
	if (f==NULL)
		fail("cannot write "+i_name);
	const bool good=(fwrite(i_data.data(),1,i_data.size(),f)==i_data.size());
	if ((fclose(f)!=0) || (!good))
		fail("error writing "+i_name);
	printf("Written %s (%u bytes)\n",i_name.c_str(),(unsigned)i_data.size());
}

///////////////////////////////// SHA-256, base64, zpaq

static string sha256(const string& i_data)
{
	libzpaq::SHA256 hash;
	for (size_t i=0;i<i_data.size();i++)
		hash.put((unsigned char)i_data[i]);
	const char* result=hash.result();
	string hexa;
	for (int i=0;i<32;i++)
	{
		char two[8];
		sprintf(two,"%02X",(unsigned)(unsigned char)result[i]);
		hexa+=two;
	}
	return hexa;
}

static const char* g_base64="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static string tobase64(const string& i_data)
{
	string out;
	for (size_t i=0;i<i_data.size();i+=3)
	{
		const size_t	left=i_data.size()-i;
		unsigned		v=(unsigned)(unsigned char)i_data[i]<<16;
		if (left>1)
			v|=(unsigned)(unsigned char)i_data[i+1]<<8;
		if (left>2)
			v|=(unsigned)(unsigned char)i_data[i+2];
		out+=g_base64[(v>>18)&63];
		out+=g_base64[(v>>12)&63];
		out+=(left>1) ? g_base64[(v>>6)&63] : '=';
		out+=(left>2) ? g_base64[v&63] : '=';
	}
	return out;
}

static string frombase64(const string& i_text)
{
	if ((i_text=="") || (i_text.size()%4!=0))
		fail("base64: the length is not a multiple of 4");
	string		out;
	unsigned	v=0;
	int			bits=0;
	size_t		end=i_text.size();
	while ((end>i_text.size()-2) && (i_text[end-1]=='='))
		end--;
	for (size_t i=0;i<end;i++)
	{
		const char* p=(i_text[i]!=0) ? strchr(g_base64,i_text[i]) : NULL;
		if (p==NULL)
			fail("base64: there is something that is not base64");
		v=(v<<6)|(unsigned)(p-g_base64);
		bits+=6;
		if (bits>=8)
		{
			bits-=8;
			out+=(char)((v>>bits)&255);
		}
	}
	/// the same text again: there is only one way to write it (no hidden bits at the end)
	if (tobase64(out)!=i_text)
		fail("base64: it is not in its canonical form");
	return out;
}

struct Memory: public libzpaq::Reader, public libzpaq::Writer
{
	const string*	source;
	size_t			position;
	string			data;
	Memory(const string* i_source): source(i_source),position(0) {}
	int get()
	{
		return (position<source->size()) ? (int)(unsigned char)(*source)[position++] : -1;
	}
	void put(int c)
	{
		if (data.size()>=16000000)
			fail("a module of more than 16MB?");
		data+=(char)c;
	}
};

static string unzpaq(const string& i_data)
{
	Memory in(&i_data);
	Memory out(NULL);
	libzpaq::decompress(&in,&out);
	return out.data;
}

///////////////////////////////// the modules

/// 64 or 32 (from the header of the .exe). Anything else is an error
static int bitsof(const string& i_exe,const string& i_name)
{
	if ((i_exe.size()>0x40) && (i_exe.compare(0,2,"MZ")==0))
	{
		const size_t pe=	(size_t)(unsigned char)i_exe[0x3c]+
							((size_t)(unsigned char)i_exe[0x3d]<<8)+
							((size_t)(unsigned char)i_exe[0x3e]<<16)+
							((size_t)(unsigned char)i_exe[0x3f]<<24);
		if ((pe<i_exe.size()) && (i_exe.size()-pe>6) && (i_exe.compare(pe,4,string("PE\0\0",4))==0))
		{
			const unsigned machine=(unsigned)(unsigned char)i_exe[pe+4]+((unsigned)(unsigned char)i_exe[pe+5]<<8);
			if (machine==0x8664)
				return 64;
			if (machine==0x14c)
				return 32;
		}
	}
	fail(i_name+" is not a 64 or 32 bit Windows executable");
	return 0;
}

static size_t skipblanks(const string& i_text,size_t i_position)
{
	while ((i_position<i_text.size()) && (strchr(" \t\r\n",i_text[i_position])!=NULL) && (i_text[i_position]!=0))
		i_position++;
	return i_position;
}

struct Embedded
{
	size_t	mimestart;	// of the base64, inside the quotes
	size_t	mimelen;
	size_t	hashstart;	// of the SHA-256, inside the quotes
	string	hash;
	string	packed;
	string	exe;
	int		bits;
};

/// The source must have exactly two modules, a 64 and a 32 bit one:
///   char zsfx_mime64[]= {"base64"};
///   string zsfx_hash = "SHA-256";
/// The third zsfx_mime64[] ("ERRORE" in base64) is for the systems without SFX
static vector<Embedded> findmodules(const string& i_source)
{
	const string		token="zsfx_mime64[]";
	vector<Embedded>	modules;
	for (size_t p=i_source.find(token);p!=string::npos;p=i_source.find(token,p+1))
	{
		size_t q=skipblanks(i_source,p+token.size());
		if ((q>=i_source.size()) || (i_source[q]!='='))
			fail("zsfx_mime64[] without its =");
		q=skipblanks(i_source,q+1);
		if ((q>=i_source.size()) || (i_source[q]!='{'))
			fail("zsfx_mime64[] without its {");
		q=skipblanks(i_source,q+1);
		if ((q>=i_source.size()) || (i_source[q]!='"'))
			fail("zsfx_mime64[] without its quotes");
		const size_t	start=q+1;
		const size_t	end=i_source.find('"',start);
		if (end==string::npos)
			fail("zsfx_mime64[] does not end");
		const string	mime=i_source.substr(start,end-start);
		if (mime=="RVJST1I=")
			continue;

		/// nothing else between the base64 and its hash
		q=skipblanks(i_source,end+1);
		if (i_source.compare(q,2,"};")!=0)
			fail("after the base64 there is something else");
		q=skipblanks(i_source,q+2);
		if (i_source.compare(q,6,"string")!=0)
			fail("after the base64 there is not the hash");
		q=skipblanks(i_source,q+6);
		if (i_source.compare(q,9,"zsfx_hash")!=0)
			fail("after the base64 there is not zsfx_hash");
		q=skipblanks(i_source,q+9);
		if (i_source.compare(q,1,"=")!=0)
			fail("zsfx_hash without its =");
		q=skipblanks(i_source,q+1);
		if ((i_source.compare(q,1,"\"")!=0) || (q+66>=i_source.size()) || (i_source.compare(q+65,2,"\";")!=0))
			fail("zsfx_hash is not a SHA-256");

		Embedded one;
		one.mimestart	=start;
		one.mimelen		=mime.size();
		one.hashstart	=q+1;
		one.hash		=i_source.substr(q+1,64);
		one.packed		=frombase64(mime);
		one.exe			=unzpaq(one.packed);
		one.bits		=bitsof(one.exe,"a module in the source");
		modules.push_back(one);
	}
	if ((modules.size()!=2) || (modules[0].bits==modules[1].bits))
		fail("the source must have two modules, one of 64 and one of 32 bit");
	return modules;
}

static string versionline(int i_bits,const string& i_version)
{
	return (i_bits==64) ? "#define ZSFX_VERSION \"SFX64 "+i_version+",\"" : "#define ZSFX_VERSION \"-SFX32 "+i_version+",\"";
}

/// the version of a module: 1 to 15 digits and dots
static void checkversion(const string& i_version)
{
	if ((i_version=="") || (i_version.size()>15) || (i_version.find_first_not_of("0123456789.")!=string::npos))
		fail("the version must be something like 66.1");
}

static void setversion(string& io_source,int i_bits,const string& i_version)
{
	const string	begin=(i_bits==64) ? "#define ZSFX_VERSION \"SFX64 " : "#define ZSFX_VERSION \"-SFX32 ";
	const size_t	p=io_source.find(begin);
	if ((p==string::npos) || (io_source.find(begin,p+1)!=string::npos))
		fail("the source must have exactly one line like "+begin);
	const size_t	end=io_source.find(",\"",p+begin.size());
	if ((end==string::npos) || (end-p-begin.size()>15))
		fail("cannot find the end of the version");
	io_source.replace(p,end+2-p,versionline(i_bits,i_version));
}

///////////////////////////////// commands

static int inject(char** argv)
{
	string			source	=load(argv[2]);
	const string	version	=argv[4];
	checkversion(version);

	for (int bits=64;bits>=32;bits-=32)
	{
		const char*		exename	=(bits==64) ? argv[5] : argv[7];
		const char*		zpaqname=(bits==64) ? argv[6] : argv[8];
		const string	exe		=load(exename);
		const string	packed	=load(zpaqname);
		if (bitsof(exe,exename)!=bits)
			fail(string(exename)+" is not the module expected here: first the 64 bit one, then the 32 bit one");
		if (exe.find("v"+version+" by Franco Corbelli")==string::npos)
			fail(string(exename)+" is not version "+version);
		if (unzpaq(packed)!=exe)
			fail(string(zpaqname)+" does not decompress to "+exename);

		/// every time again: the positions change. First the hash, that comes after
		const vector<Embedded>	modules=findmodules(source);
		const Embedded&			one=(modules[0].bits==bits) ? modules[0] : modules[1];
		const string			mime=tobase64(packed);
		const string			hash=sha256(exe);
		source.replace(one.hashstart,64,hash);
		source.replace(one.mimestart,one.mimelen,mime);
		setversion(source,bits,version);
		printf("SFX%d %7u bytes -> .zpaq %6u -> base64 %6u  SHA-256 %s\n",bits,(unsigned)exe.size(),(unsigned)packed.size(),(unsigned)mime.size(),hash.c_str());
	}
	save(argv[3],source);
	return 0;
}

static int extract(char** argv)
{
	const vector<Embedded> modules=findmodules(load(argv[2]));
	for (size_t i=0;i<modules.size();i++)
		save((modules[i].bits==64) ? argv[3] : argv[4],modules[i].exe);
	return 0;
}

static int verify(char** argv)
{
	const vector<Embedded>	modules=findmodules(load(argv[2]));
	int						different=0;
	for (size_t i=0;i<modules.size();i++)
	{
		const Embedded&	one=modules[i];
		const char*		name=(one.bits==64) ? argv[3] : argv[4];
		const string	built=load(name);
		const string	hash=sha256(one.exe);
		const bool		samehash=(hash==one.hash);
		const bool		samefile=(built==one.exe);
		printf("SFX%d inside the source: %7u bytes, SHA-256 %s\n",one.bits,(unsigned)one.exe.size(),hash.c_str());
		printf("      hash in the source : %s\n",samehash ? "OK" : ("DIFFERENT "+one.hash).c_str());
		printf("      %-19s: %s\n",name,samefile ? "OK, byte by byte" : ("DIFFERENT, SHA-256 "+sha256(built)).c_str());
		if ((!samehash) || (!samefile))
			different++;
	}
	printf("%s\n",different ? "*** DIFFERENT: the modules in the source are NOT the ones you have built ***" : "OK: the modules in the source are exactly the ones you have built");
	return different ? 1 : 0;
}

static int check(const string& i_name)
{
	const string	list=load(i_name);
	int				good=0;
	int				bad=0;
	for (size_t p=0;p<list.size();)
	{
		size_t end=list.find('\n',p);
		if (end==string::npos)
			end=list.size();
		string line=list.substr(p,end-p);
		p=end+1;
		while ((line!="") && strchr("\r \t",line[line.size()-1]))
			line.erase(line.size()-1);
		if ((line=="") || (line[0]=='#'))
			continue;
		if ((line.size()<67) || (line.compare(64,2,"  ")!=0))
			fail("wrong line in "+i_name+": "+line);
		const string	name=line.substr(66);
		string			expected=line.substr(0,64);
		for (size_t i=0;i<expected.size();i++)
			if ((expected[i]>='a') && (expected[i]<='f'))
				expected[i]=(char)(expected[i]-'a'+'A');
		const string	found=sha256(load(name));
		if (found==expected)
			good++;
		else
			bad++;
		printf("%s %s\n",(found==expected) ? "OK       " : "DIFFERENT",name.c_str());
	}
	if (good+bad==0)
		fail("nothing to check in "+i_name);
	printf("%s: %d OK, %d different\n",i_name.c_str(),good,bad);
	return bad ? 1 : 0;
}

int main(int argc,char** argv)
{
	try
	{
		const string command=(argc>1) ? argv[1] : "";
		if ((command=="sha256") && (argc>2))
		{
			for (int i=2;i<argc;i++)
				printf("%s  %s\n",sha256(load(argv[i])).c_str(),argv[i]);
			return 0;
		}
		if ((command=="check") && (argc==3))
			return check(argv[2]);
		if ((command=="mime") && (argc==4))
		{
			save(argv[3],tobase64(load(argv[2])));
			return 0;
		}
		if ((command=="inject") && (argc==9))
			return inject(argv);
		if ((command=="extract") && (argc==5))
			return extract(argv);
		if ((command=="verify") && (argc==5))
			return verify(argv);
	}
	catch (std::exception& e)
	{
		fflush(stdout);
		fprintf(stderr,"sfxtool error: %s\n",e.what());
		return 2;
	}
	printf("sfxtool sha256  FILE...\n");
	printf("sfxtool check   SHA256SUMS.txt\n");
	printf("sfxtool mime    INPUT OUTPUT\n");
	printf("sfxtool inject  SOURCE NEWSOURCE VERSION zsfx.exe zsfx.zpaq zsfx32.exe zsfx32.zpaq\n");
	printf("sfxtool extract SOURCE zsfx.exe zsfx32.exe\n");
	printf("sfxtool verify  SOURCE zsfx.exe zsfx32.exe\n");
	return 2;
}
